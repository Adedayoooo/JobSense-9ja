import logging
import time

from src.analyzers import ask, analyze_job_description, analyze_cv
from src.rag import retrieve_company_context

logger = logging.getLogger(__name__)

def _to_number(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default

def _clean_skills(*skill_lists):
    try:
        skills = set()
        for skill_list in skill_lists:
            for skill in skill_list or []:
                if isinstance(skill, str) and skill.strip():
                    skills.add(skill.lower().strip())
        return skills
    except Exception as e:
        logger.error(f"The following error occurred: {e}")
        raise 

def analyze_gap(jd_analysis: dict, cv_analysis: dict) -> dict:
    try:
        jd_skills = _clean_skills(jd_analysis.get("required_skills"))
        cv_skills = _clean_skills(cv_analysis.get("technical_skills"),cv_analysis.get("ml_specific_skills"),
        cv_analysis.get("tools_and_frameworks"),
        )
        matched = jd_skills & cv_skills
        missing = jd_skills - cv_skills
        skill_score = (len(matched) / len(jd_skills) * 100) if jd_skills else 50
        
        jd_years = _to_number(jd_analysis.get("experience_years_required"))
        cv_years = _to_number(cv_analysis.get("total_experience_years"))
        gap_years = jd_years - cv_years
        
        if gap_years > 2:
            penalty = 20
        elif gap_years > 0:
            penalty = 10
        else:
            penalty = 0
            
        final_score = max(0, min(100, skill_score - penalty))
        logger.info(
            f"Gap computed: score={final_score:.0f}, matched={len(matched)}, "
            f"missing={len(missing)}, years_gap={gap_years:.1f}"
        )
        
        prompt = f"""
        A candidate is applying for a job. Here is the analysis:
        Job requires: {jd_analysis.get("required_skills")}
        Job seniority: {jd_analysis.get("seniority")}
        Years required: {jd_years:.0f}
        Candidate has: {sorted(cv_skills)}
        Candidate experience: {cv_years:.0f} years
        Candidate strengths: {cv_analysis.get("strengths")}
        Candidate gaps: {cv_analysis.get("gaps")}
        
        Matched skills: {sorted(matched)}
        Missing skills: {sorted(missing)}
        Match score: {final_score:.0f}%
        
        Return JSON with these fields:
        {{
        "verdict": "Strong Match or Decent Match or Stretch Role or Unlikely Match",
        "should_apply": true or false,
        "one_line_summary": "one honest sentence about fit",
        "quick_wins": ["things candidate can add to CV to look stronger for THIS role"],
        "honest_advice": "2 sentences of real advice about whether and how to apply"
        }}
        """
        llm_verdict = ask(prompt, temperature=0.2, as_json=True)
        return {
            "match_score":      round(final_score),
            "matched_skills":   sorted(matched),
            "missing_skills":   sorted(missing),
            "experience_gap":   gap_years,
            "verdict":          llm_verdict.get("verdict") or "Unknown",
            "should_apply":     llm_verdict.get("should_apply"),
            "one_line_summary": llm_verdict.get("one_line_summary") or "",
            "quick_wins":       llm_verdict.get("quick_wins") or [],
            "honest_advice":    llm_verdict.get("honest_advice") or "",
        }
    except Exception as e:
        logger.error(f"The following error occurred: {e}")
        raise

def generate_cover_letter(
    jd_analysis: dict,
    cv_analysis: dict,
    gap_analysis: dict
) -> str:
    try:
        company = jd_analysis.get("company_name") or "the company"
        if company.strip().lower() == "unknown:company = "the company"
        role = jd_analysis.get("role_title") or "the role"
        company_context = retrieve_company_context(company, role)
        project_lines = [
            f"{p.get('name', 'Project')}: {p.get('description', '')}"
            for p in (cv_analysis.get("projects") or [])
            if isinstance(p, dict)
        ]
        
        prompt = f"""
        You are an expert career coach writing a cover letter for a Nigerian ML engineer applying for a job.
        
        Write a cover letter that is:
        - Specific to THIS company and THIS role (not generic)
        - Honest about experience level (don't overclaim)
        - Focused on impact and results, not just skills listed
        - Professional but confident — not stiff or robotic
        - Maximum 4 paragraphs
        - NO clichés like "I am writing to express my interest"
        - Based ONLY on the facts given below. Never invent employers,metrics, results, tools or skills.
        - Uses the company intelligence only where relevant. Never quote salary figures or repeat negative claims about the company.
        
        INFORMATION TO USE:
        About the role:
        - Company: {company}
        - Role: {role}
        - They need: {jd_analysis.get("required_skills")}
        - Key responsibilities: {jd_analysis.get("key_responsibilities")}
        - Seniority: {jd_analysis.get("seniority")}
        
        About the candidate:
        - Name: {cv_analysis.get("candidate_name")}
        - Skills: {cv_analysis.get("technical_skills")}
        - Projects: {project_lines}
        - Strengths: {cv_analysis.get("strengths")}
        - Education: {cv_analysis.get("education")}
        
        Match analysis:
        - Score: {gap_analysis.get("match_score")}%
        - Matched skills: {gap_analysis.get("matched_skills")}
        - Honest advice: {gap_analysis.get("honest_advice")}
        
        Company intelligence from knowledge base: {company_context}
        
        Write ONLY the cover letter body.
        No subject line. No date.
        Start with "Dear Hiring Manager" or the specific team if known.
        """
        logger.info(f"Writing cover letter for role='{role}', company='{company}'")
        return ask(prompt, temperature=0.7)
    except Exception as e:
        logger.error(f"The following error occurred: {e}")
        raise

def jobsense(job_description: str, cv_text: str) -> dict:
    try:
        if not job_description.strip() or not cv_text.strip():
            raise ValueError("Both the job description and the CV are required")
            
            start = time.perf_counter()
            logger.info(
                f"Pipeline started (JD {len(job_description)} chars, CV {len(cv_text)} chars)"
            )
            
            jd = analyze_job_description(job_description)
            cv = analyze_cv(cv_text)
            gap = analyze_gap(jd, cv)
            letter = generate_cover_letter(jd, cv, gap)
            
            logger.info(f"Pipeline finished in {time.perf_counter() - start:.1f}s")
            return {
                "job": jd,
                "candidate": cv,
                "gap": gap,
                "cover_letter": letter,
            }
    except Exception as e:
        logger.error(f"The following error occurred: {e}")
        raise

def print_report(output: dict):
    try:
        gap = output["gap"]
        job = output["job"]

        score = gap["match_score"]
        filled = score // 10

        role = job.get("role_title", "Unknown")
        company = job.get("company_name", "Unknown")

        print("\nJOBSENSE NIGERIA - APPLICATION REPORT")
        print(f"Role: {role} at {company}")
        print(f"Match:{score}%")
        print(f"Verdict: {gap['verdict']}")

        print(f"\nSkills you have ({len(gap['matched_skills'])}):")
        for skill in gap["matched_skills"]:
            print(f" - {skill}")

        print(f"\nSkills you are missing ({len(gap['missing_skills'])}):")
        for skill in gap["missing_skills"]:
            print(f" - {skill}")

        print("\nQuick wins:")
        for win in gap["quick_wins"]:
            print(f" - {win}")

        print("\nAdvice:")
        print(f"{gap['honest_advice']}")

        print("Cover letter")
        print(output["cover_letter"])

    except Exception as e:
        logger.error(f"Could not print the report: {e}")
        raise
