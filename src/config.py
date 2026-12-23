import os
import logging 

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")

MODEL = "llama-3.1-8b-instant"

APP_TITLE       = "JobSense Nigeria"
APP_DESCRIPTION = "AI-powered job application assistant for Nigerian tech job seekers"
VERSION         = "1.0.0"

EMBEDDING_MODEL   = "all-MiniLM-L6-v2"
CHROMA_DB_PATH = "/tmp/chroma_db"
COLLECTION_NAME   = "nigerian_companies"
RAG_RESULTS_COUNT = 3

HAS_API_KEY = bool(GROQ_API_KEY)
print(f"""[CONFIG] Loaded. 
{APP_TITLE} app, v{VERSION}, powered by {MODEL}. Key present: {HAS_API_KEY}, Embedding Model: {EMBEDDING_MODEL}""")

logging.basicConfig(level=logging.INFO, format='%(asctime)s | %(levelname)s | %(name)s | %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
