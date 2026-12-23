import json
import logging
import time
import groq
from fastapi import FastAPI, HTTPException
from app.schemas import AnalyzeRequest, AnalyzeResponse
from src.config import APP_TITLE, APP_DESCRIPTION, VERSION, MODEL, HAS_API_KEY
from src.pipeline import jobsense

logger = logging.getLogger(__name__)

app = FastAPI(
    title=APP_TITLE,
    description=APP_DESCRIPTION,
    version=VERSION,
)

@app.get("/")
def root():
    return {
        "app": APP_TITLE,
        "version": VERSION,
        "status": "running",
        "endpoints": {
            "analyze": "POST /analyze",
            "health": "GET /health",
            "docs": "GET /docs",
        },
    }

@app.get("/health")
def health():
    return {
        "status": "healthy" if HAS_API_KEY else "degraded",
        "model": MODEL,
        "api_key_configured": HAS_API_KEY,
    }

@app.post("/analyze", response_model=AnalyzeResponse)
def analyze(request: AnalyzeRequest):
    start = time.perf_counter()
    logger.info(
        f"POST /analyze (JD {len(request.job_description)} chars, "
        f"CV {len(request.cv_text)} chars)"
    )

    try:
        result = jobsense(
            job_description=request.job_description,
            cv_text=request.cv_text,
        )
        logger.info(f"/analyze OK in {time.perf_counter() - start:.1f}s")
        return result

    except ValueError as e:
        logger.warning(f"Bad input: {e}")
        raise HTTPException(status_code=400, detail=str(e))

    except groq.RateLimitError:
        logger.warning("Groq rate limit reached")
        raise HTTPException(
            status_code=429,
            detail="The service is busy right now. Please try again in a minute.",
        )

    except json.JSONDecodeError:
        logger.error("The model returned invalid JSON")
        raise HTTPException(
            status_code=502,
            detail="The AI model returned an unreadable response. Please try again.",
        )

    except Exception:
        logger.exception("Unexpected error in /analyze")
        raise HTTPException(
            status_code=500,
            detail="Something went wrong on our side. Please try again later.",
        )
