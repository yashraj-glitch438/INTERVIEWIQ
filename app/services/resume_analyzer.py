"""Resume ATS, structured extraction, and tailored question service via Gemini."""

from __future__ import annotations

from typing import Any

from app.extensions import db
from app.models import Resume, ResumeDetail, User
from app.services.gemini_client import GeminiClient

RESUME_SYSTEM_INSTRUCTION = (
    "You are an expert technical recruiter and ATS resume analyzer on INTERVIEWIQ. "
    "Extract accurate structured candidate information from resumes without inventing facts, "
    "score ATS alignment objectively, and generate targeted interview questions grounded in the candidate's actual resume."
)


def _clamp_int(val: Any, default: int = 75) -> int:
    try:
        num = round(float(val))
    except (TypeError, ValueError):
        return default
    return max(0, min(100, num))


def _str_list(val: Any, limit: int = 20) -> list[str]:
    if not isinstance(val, list):
        return []
    return [str(x).strip() for x in val if str(x).strip()][:limit]


def _dict_list(val: Any, limit: int = 10) -> list[dict[str, Any]]:
    if not isinstance(val, list):
        return []
    return [item for item in val if isinstance(item, dict)][:limit]


class ResumeAnalyzer:
    """Analyzes parsed resume text and persists Resume + ResumeDetail + tailored questions."""

    def __init__(self, gemini_client: GeminiClient | None = None) -> None:
        self.gemini = gemini_client or GeminiClient.from_app_config()

    def analyze_and_save(
        self,
        user: User,
        *,
        original_filename: str,
        stored_filename: str,
        mime_type: str,
        file_size_bytes: int,
        extracted_text: str,
        target_role: str = "Software Engineer",
        job_description: str = "",
    ) -> dict[str, Any]:
        """Extract structured sections via Gemini and persist Resume + ResumeDetail."""
        self.gemini.ensure_configured()

        clean_role = (target_role or user.target_role or "Software Engineer").strip()[:120]
        clean_jd = (job_description or "").strip()[:4000]

        prompt = self._build_analysis_prompt(
            extracted_text=extracted_text,
            target_role=clean_role,
            job_description=clean_jd,
        )
        raw = self.gemini.generate_json(
            prompt,
            system_instruction=RESUME_SYSTEM_INSTRUCTION,
            temperature=0.25,
        )

        ats_score = _clamp_int(raw.get("ats_score"), 76)
        skills = _str_list(raw.get("skills"), limit=30)
        education = _dict_list(raw.get("education"), limit=8)
        projects = _dict_list(raw.get("projects"), limit=10)
        experience = _dict_list(raw.get("experience"), limit=10)
        certifications = _str_list(raw.get("certifications"), limit=10)
        matched_keywords = _str_list(raw.get("matched_keywords"), limit=20)
        missing_keywords = _str_list(raw.get("missing_keywords"), limit=20)
        suggestions = _str_list(raw.get("improvement_suggestions"), limit=10)
        interview_questions = _dict_list(raw.get("interview_questions"), limit=8)

        analysis_payload = {
            "summary_text": str(raw.get("summary_text") or "").strip(),
            "education": education,
            "projects": projects,
            "experience": experience,
            "certifications": certifications,
            "matched_keywords": matched_keywords,
            "missing_keywords": missing_keywords,
            "improvement_suggestions": suggestions,
            "interview_questions": interview_questions,
        }

        resume = Resume(
            user_id=user.id,
            original_filename=original_filename[:255],
            stored_filename=stored_filename[:255],
            mime_type=mime_type[:120],
            file_size_bytes=max(0, int(file_size_bytes)),
            extracted_text=extracted_text,
            target_role=clean_role,
            job_description=clean_jd or None,
            ats_score=ats_score,
            parsed_skills_json=skills,
            analysis_json=analysis_payload,
        )
        db.session.add(resume)
        db.session.flush()

        detail = ResumeDetail(
            resume_id=resume.id,
            user_id=user.id,
            candidate_name=str(raw.get("candidate_name") or user.full_name).strip()[:120],
            candidate_email=str(raw.get("candidate_email") or user.email).strip()[:255],
            phone=str(raw.get("phone") or "").strip()[:40],
            summary_text=analysis_payload["summary_text"] or None,
            education_json=education,
            experience_json=experience,
            projects_json=projects,
            skills_json=skills,
            certifications_json=certifications,
            ats_score=ats_score,
            matched_keywords_json=matched_keywords,
            missing_keywords_json=missing_keywords,
            improvement_suggestions_json=suggestions,
        )
        db.session.add(detail)
        db.session.commit()

        return resume.to_dict()

    def generate_resume_questions(
        self,
        user: User,
        resume: Resume,
        *,
        count: int = 5,
    ) -> list[dict[str, Any]]:
        """Generate fresh tailored interview questions grounded in a stored resume."""
        self.gemini.ensure_configured()

        q_count = max(3, min(10, int(count or 5)))
        details_block = ""
        if resume.details is not None:
            details_block = (
                f"Extracted Skills: {', '.join(resume.details.skills_json or [])}\n"
                f"Projects: {resume.details.projects_json or []}\n"
                f"Experience: {resume.details.experience_json or []}\n"
            )

        prompt = f"""
Generate {q_count} realistic technical and behavioral interview questions tailored specifically to this candidate's resume.
Target Role: {resume.target_role}
{details_block}
Resume Text:
{(resume.extracted_text or '')[:4500]}

Return strictly a JSON object with:
- "questions": list of {q_count} objects, each containing:
  - "topic": short topic string
  - "difficulty": "Easy" | "Medium" | "Hard"
  - "question_text": specific interview question referencing their projects, skills, or experience
  - "rationale": 1 sentence explaining why this question tests a claim or gap on the resume
""".strip()

        raw = self.gemini.generate_json(
            prompt,
            system_instruction=RESUME_SYSTEM_INSTRUCTION,
            temperature=0.45,
        )
        questions = _dict_list(raw.get("questions"), limit=10)
        if questions:
            analysis = dict(resume.analysis_json or {})
            analysis["interview_questions"] = questions
            resume.analysis_json = analysis
            db.session.commit()
        return questions

    @staticmethod
    def _build_analysis_prompt(
        *,
        extracted_text: str,
        target_role: str,
        job_description: str,
    ) -> str:
        jd_block = f"\nTarget Job Description:\n{job_description}\n" if job_description else ""
        return f"""
Analyze the following candidate resume for the target role "{target_role}".
{jd_block}
Resume Text:
{extracted_text[:6500]}

Extract structured fields ONLY from facts present in the resume text.
Return strictly a JSON object with keys:
- "candidate_name": string
- "candidate_email": string (or empty string if absent)
- "phone": string (or empty string if absent)
- "summary_text": 2-3 sentence executive summary of candidate profile
- "skills": list of extracted technical & core skills (strings)
- "education": list of objects {{"degree": "...", "institution": "...", "year": "...", "details": "..."}}
- "projects": list of objects {{"name": "...", "tech_stack": ["..."], "highlights": ["..."]}}
- "experience": list of objects {{"role": "...", "company": "...", "duration": "...", "highlights": ["..."]}}
- "certifications": list of strings
- "ats_score": integer 0-100 reflecting keyword alignment, impact metrics, and role fit
- "matched_keywords": list of role/JD keywords found in the resume
- "missing_keywords": list of important role/JD keywords missing or weak
- "improvement_suggestions": list of 3-5 concrete resume improvement suggestions
- "interview_questions": list of 5 tailored interview questions based on the resume, each as:
  {{"topic": "...", "difficulty": "Easy|Medium|Hard", "question_text": "...", "rationale": "..."}}
""".strip()
