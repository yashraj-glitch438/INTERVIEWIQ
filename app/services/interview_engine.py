"""AI Interview Engine service powered by Google Gemini."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.extensions import db
from app.models import (
    InterviewAnswer,
    InterviewQuestion,
    InterviewResult,
    InterviewSession,
    Resume,
    SkillMetric,
    User,
)
from app.services.gemini_client import GeminiClient

SYSTEM_INSTRUCTION = (
    "You are a senior technical interviewer and career coach on INTERVIEWIQ. "
    "Ask realistic, clear, single-question interview prompts, evaluate candidate answers fairly "
    "with constructive specificity, and always respond with valid JSON matching the requested schema."
)

ALLOWED_INTERVIEW_TYPES = {"technical", "behavioral", "system_design", "resume_based", "mixed"}
ALLOWED_DIFFICULTIES = {"Beginner", "Easy", "Medium", "Hard"}


def _clamp_score(value: Any, default: float = 70.0) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    return round(max(0.0, min(100.0, num)), 2)


def _as_str_list(value: Any, fallback: list[str]) -> list[str]:
    if not isinstance(value, list):
        return fallback
    cleaned = [str(item).strip() for item in value if str(item).strip()]
    return cleaned[:6] if cleaned else fallback


class InterviewEngine:
    """Orchestrates adaptive question generation, evaluation, follow-ups, and final results."""

    def __init__(self, gemini_client: GeminiClient | None = None) -> None:
        self.gemini = gemini_client or GeminiClient.from_app_config()

    def start_session(
        self,
        user: User,
        *,
        title: str = "",
        category: str = "DSA Coding",
        interview_type: str = "technical",
        difficulty: str = "Medium",
        total_questions: int = 5,
        focus_topic: str = "",
        resume_id: int | None = None,
    ) -> dict[str, Any]:
        """Validate configuration, create an interview session, and generate Question #1."""
        self.gemini.ensure_configured()

        clean_type = interview_type.strip().lower()
        if clean_type not in ALLOWED_INTERVIEW_TYPES:
            clean_type = "technical"

        clean_diff = difficulty.strip().title()
        if clean_diff not in ALLOWED_DIFFICULTIES:
            clean_diff = "Medium"

        q_count = max(2, min(10, int(total_questions or 5)))
        clean_category = (category or "DSA Coding").strip()[:80]
        clean_topic = (focus_topic or "").strip()[:120]

        resume: Resume | None = None
        if resume_id is not None:
            resume = Resume.query.filter_by(id=resume_id, user_id=user.id).first()

        session_title = title.strip()[:180] if title.strip() else (
            f"{clean_topic} ({clean_category})" if clean_topic else f"{clean_category} AI Interview"
        )

        prompt = self._build_first_question_prompt(
            user=user,
            category=clean_category,
            interview_type=clean_type,
            difficulty=clean_diff,
            focus_topic=clean_topic,
            resume=resume,
        )
        generated = self.gemini.generate_json(
            prompt,
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.5,
        )

        question_text = str(generated.get("question_text") or "").strip()
        if not question_text:
            raise ValueError("Gemini returned an empty question.")

        topic = str(generated.get("topic") or clean_topic or clean_category).strip()[:120]
        rubric = generated.get("expected_rubric")
        if not isinstance(rubric, dict):
            rubric = {
                "key_points": _as_str_list(generated.get("key_points"), ["Clarity", "Correctness", "Tradeoffs"])
            }

        session = InterviewSession(
            user_id=user.id,
            resume_id=resume.id if resume else None,
            title=session_title,
            category=clean_category,
            interview_type=clean_type,
            difficulty=clean_diff,
            status="in_progress",
            total_questions=q_count,
            duration_mins=q_count * 6,
        )
        db.session.add(session)
        db.session.flush()

        q1 = InterviewQuestion(
            session_id=session.id,
            question_order=1,
            topic=topic,
            difficulty=clean_diff,
            question_text=question_text,
            expected_rubric_json=rubric,
        )
        db.session.add(q1)
        db.session.commit()

        return self.get_session_state(user, session.id)

    def get_session_state(self, user: User, session_id: int) -> dict[str, Any] | None:
        """Return session metadata, active question (one at a time), answered history, and result."""
        session = InterviewSession.query.filter_by(id=session_id, user_id=user.id).first()
        if session is None:
            return None

        questions = (
            InterviewQuestion.query.filter_by(session_id=session.id)
            .order_by(InterviewQuestion.question_order.asc())
            .all()
        )

        current_question: dict[str, Any] | None = None
        history: list[dict[str, Any]] = []

        for q in questions:
            if q.answer is None:
                if current_question is None and session.status == "in_progress":
                    current_question = {
                        "id": q.id,
                        "question_order": q.question_order,
                        "topic": q.topic,
                        "difficulty": q.difficulty,
                        "question_text": q.question_text,
                        "is_followup": q.question_order > 1 and bool((q.expected_rubric_json or {}).get("is_followup")),
                    }
            else:
                history.append(
                    {
                        "question": {
                            "id": q.id,
                            "question_order": q.question_order,
                            "topic": q.topic,
                            "difficulty": q.difficulty,
                            "question_text": q.question_text,
                        },
                        "answer": q.answer.to_dict(),
                    }
                )

        return {
            "session": session.to_summary_dict(),
            "answered_count": len(history),
            "current_question": current_question,
            "history": history,
            "result": session.result.to_dict() if session.result else None,
        }

    def submit_answer(
        self,
        user: User,
        *,
        session_id: int,
        question_id: int | None,
        answer_text: str,
        time_taken_sec: int = 0,
    ) -> dict[str, Any]:
        """Evaluate the candidate's answer and generate an adaptive follow-up or next question."""
        self.gemini.ensure_configured()

        session = InterviewSession.query.filter_by(id=session_id, user_id=user.id).first()
        if session is None:
            raise LookupError("Interview session not found.")
        if session.status != "in_progress":
            raise ValueError("This interview session is already completed.")

        if question_id is not None:
            question = InterviewQuestion.query.filter_by(id=question_id, session_id=session.id).first()
        else:
            question = (
                InterviewQuestion.query.filter_by(session_id=session.id)
                .order_by(InterviewQuestion.question_order.desc())
                .first()
            )

        if question is None:
            raise LookupError("Question not found for this session.")
        if question.answer is not None:
            raise ValueError("This question has already been answered.")

        clean_answer = answer_text.strip()
        if len(clean_answer) < 10:
            raise ValueError("Please provide a more detailed answer (at least 10 characters).")

        eval_prompt = self._build_evaluation_prompt(session=session, question=question, answer_text=clean_answer)
        evaluation = self.gemini.generate_json(
            eval_prompt,
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.25,
        )

        score = _clamp_score(evaluation.get("score"), 72.0)
        raw_subscores = evaluation.get("subscores") if isinstance(evaluation.get("subscores"), dict) else {}
        subscores = {
            "technical_accuracy": _clamp_score(raw_subscores.get("technical_accuracy"), score),
            "clarity": _clamp_score(raw_subscores.get("clarity"), score),
            "depth": _clamp_score(raw_subscores.get("depth"), score),
            "structure": _clamp_score(raw_subscores.get("structure"), score),
        }
        strengths = _as_str_list(evaluation.get("strengths"), ["Addressed the core question."])
        improvements = _as_str_list(evaluation.get("improvements"), ["Include concrete tradeoffs and edge cases."])
        ideal_answer = str(evaluation.get("ideal_answer") or "").strip()
        ai_feedback = str(evaluation.get("ai_feedback") or "Solid attempt. Review the suggested improvements.").strip()

        answer = InterviewAnswer(
            question_id=question.id,
            answer_text=clean_answer,
            time_taken_sec=max(0, int(time_taken_sec or 0)),
            score=score,
            subscores_json=subscores,
            strengths_json=strengths,
            improvements_json=improvements,
            ideal_answer=ideal_answer,
            ai_feedback=ai_feedback,
        )
        db.session.add(answer)
        self._update_skill_metric(user.id, session.category, score)

        answered_total = question.question_order
        next_question_payload: dict[str, Any] | None = None
        completed_result: dict[str, Any] | None = None

        if answered_total < session.total_questions:
            followup_angle = str(evaluation.get("followup_angle") or "").strip()
            needs_followup = bool(evaluation.get("needs_followup", score < 82))
            next_q_data = self._generate_next_question(
                user=user,
                session=session,
                prev_question=question,
                prev_answer=clean_answer,
                eval_score=score,
                improvements=improvements,
                needs_followup=needs_followup,
                followup_angle=followup_angle,
                next_order=answered_total + 1,
            )
            rubric = next_q_data.get("expected_rubric")
            if not isinstance(rubric, dict):
                rubric = {"key_points": _as_str_list(next_q_data.get("key_points"), ["Clarity", "Depth"])}
            rubric["is_followup"] = bool(next_q_data.get("is_followup", needs_followup))

            next_q = InterviewQuestion(
                session_id=session.id,
                question_order=answered_total + 1,
                topic=str(next_q_data.get("topic") or question.topic).strip()[:120],
                difficulty=str(next_q_data.get("difficulty") or session.difficulty).strip()[:40],
                question_text=str(next_q_data.get("question_text") or "").strip(),
                expected_rubric_json=rubric,
            )
            db.session.add(next_q)
            db.session.flush()
            next_question_payload = {
                "id": next_q.id,
                "question_order": next_q.question_order,
                "topic": next_q.topic,
                "difficulty": next_q.difficulty,
                "question_text": next_q.question_text,
                "is_followup": bool(rubric.get("is_followup")),
            }

        db.session.commit()

        if answered_total >= session.total_questions:
            completed_result = self.complete_session(user, session.id)

        return {
            "evaluation": answer.to_dict(),
            "next_question": next_question_payload,
            "is_final_question": answered_total >= session.total_questions,
            "result": completed_result,
            "state": self.get_session_state(user, session.id),
        }

    def complete_session(self, user: User, session_id: int) -> dict[str, Any]:
        """Finalize session, compute overall score, and persist an InterviewResult."""
        session = InterviewSession.query.filter_by(id=session_id, user_id=user.id).first()
        if session is None:
            raise LookupError("Interview session not found.")

        if session.result is not None and session.status == "completed":
            return session.result.to_dict()

        questions = (
            InterviewQuestion.query.filter_by(session_id=session.id)
            .order_by(InterviewQuestion.question_order.asc())
            .all()
        )
        answered = [q for q in questions if q.answer is not None]
        if not answered:
            raise ValueError("Answer at least one question before completing the interview.")

        scores = [float(q.answer.score or 0) for q in answered]
        avg_overall = round(sum(scores) / len(scores), 2)

        def _avg_sub(key: str) -> float:
            vals = [float((q.answer.subscores_json or {}).get(key, avg_overall)) for q in answered]
            return round(sum(vals) / len(vals), 2)

        tech_score = _avg_sub("technical_accuracy")
        comm_score = _avg_sub("clarity")
        ps_score = _avg_sub("depth")
        conf_score = _avg_sub("structure")

        verdict = (
            "Strong Hire"
            if avg_overall >= 85
            else "Hire Ready"
            if avg_overall >= 72
            else "Developing"
            if avg_overall >= 55
            else "Needs Practice"
        )

        summary_data = self._synthesize_summary(session=session, answered=answered, avg_overall=avg_overall, verdict=verdict)
        strengths = _as_str_list(summary_data.get("strengths"), ["Completed structured interview responses."])
        weaknesses = _as_str_list(summary_data.get("weaknesses"), ["Deepen edge-case and complexity analysis."])
        recommendations = _as_str_list(
            summary_data.get("recommendations"),
            ["Review ideal answers and re-practice weaker subtopics."],
        )
        summary_text = str(
            summary_data.get("summary_text")
            or f"Completed {len(answered)} questions with an overall score of {avg_overall}%."
        ).strip()

        total_sec = sum(q.answer.time_taken_sec for q in answered)
        session.duration_mins = max(1, round(total_sec / 60)) if total_sec > 0 else session.duration_mins
        session.overall_score = avg_overall
        session.status = "completed"
        session.completed_at = datetime.now(timezone.utc)
        session.summary_json = {
            "verdict": verdict,
            "strengths": strengths,
            "weaknesses": weaknesses,
            "recommendations": recommendations,
            "summary_text": summary_text,
        }

        result = InterviewResult(
            session_id=session.id,
            user_id=user.id,
            overall_score=avg_overall,
            technical_score=tech_score,
            communication_score=comm_score,
            problem_solving_score=ps_score,
            confidence_score=conf_score,
            verdict=verdict,
            strengths_json=strengths,
            weaknesses_json=weaknesses,
            recommendations_json=recommendations,
            summary_text=summary_text,
        )
        db.session.add(result)

        # Refresh user readiness score & streak
        user.readiness_score = max(0, min(100, round((user.readiness_score * 0.6) + (avg_overall * 0.4))))
        if user.streak_days < 365:
            user.streak_days += 1

        db.session.commit()
        return result.to_dict()

    def _generate_next_question(
        self,
        *,
        user: User,
        session: InterviewSession,
        prev_question: InterviewQuestion,
        prev_answer: str,
        eval_score: float,
        improvements: list[str],
        needs_followup: bool,
        followup_angle: str,
        next_order: int,
    ) -> dict[str, Any]:
        prior_topics = [
            q.topic
            for q in InterviewQuestion.query.filter_by(session_id=session.id)
            .order_by(InterviewQuestion.question_order.asc())
            .all()
        ]
        mode_note = (
            f"Generate a targeted adaptive FOLLOW-UP question building directly on the candidate's previous answer. Follow-up angle: {followup_angle or '; '.join(improvements)}"
            if needs_followup
            else f"Generate a fresh, non-duplicate next question (#{next_order}) in {session.category} avoiding already covered topics: {', '.join(prior_topics)}."
        )

        prompt = f"""
Candidate Profile:
- Target Role: {user.target_role}
- Experience Level: {user.experience_level}
- Interview Category: {session.category} ({session.interview_type})
- Difficulty: {session.difficulty}
- Question Number: {next_order} of {session.total_questions}

Previous Question:
{prev_question.question_text}

Candidate's Previous Answer (Score: {eval_score}/100):
{prev_answer}

Identified Gaps:
{"; ".join(improvements)}

Task:
{mode_note}

Return strictly a JSON object with keys:
- "topic": short topic string
- "difficulty": "{session.difficulty}"
- "is_followup": boolean ({str(needs_followup).lower()})
- "question_text": clear single interview question (no multi-question lists)
- "expected_rubric": {{"key_points": ["point 1", "point 2", "point 3"]}}
""".strip()
        data = self.gemini.generate_json(prompt, system_instruction=SYSTEM_INSTRUCTION, temperature=0.5)
        if not str(data.get("question_text") or "").strip():
            raise ValueError("Gemini returned an empty follow-up question.")
        return data

    def _synthesize_summary(
        self,
        *,
        session: InterviewSession,
        answered: list[InterviewQuestion],
        avg_overall: float,
        verdict: str,
    ) -> dict[str, Any]:
        if not self.gemini.is_configured():
            return {}
        transcript = "\n\n".join(
            f"Q{q.question_order} ({q.topic}, Score {q.answer.score}%): {q.question_text}\n"
            f"Feedback: {q.answer.ai_feedback}"
            for q in answered
        )
        prompt = f"""
Synthesize a final interview report for a {session.category} ({session.difficulty}) mock interview.
Overall Score: {avg_overall}/100
Verdict: {verdict}

Question Breakdown:
{transcript}

Return strictly a JSON object with:
- "strengths": list of 2-4 concise strengths
- "weaknesses": list of 2-4 specific areas to improve
- "recommendations": list of 2-4 actionable study recommendations
- "summary_text": 2-3 sentence executive summary
""".strip()
        try:
            return self.gemini.generate_json(prompt, system_instruction=SYSTEM_INSTRUCTION, temperature=0.3)
        except Exception:
            return {}

    @staticmethod
    def _build_first_question_prompt(
        *,
        user: User,
        category: str,
        interview_type: str,
        difficulty: str,
        focus_topic: str,
        resume: Resume | None,
    ) -> str:
        resume_context = ""
        if resume is not None:
            parts: list[str] = []
            if resume.details is not None:
                if resume.details.skills_json:
                    parts.append(f"Skills: {', '.join(resume.details.skills_json[:20])}")
                if resume.details.projects_json:
                    parts.append(f"Projects: {resume.details.projects_json[:5]}")
                if resume.details.experience_json:
                    parts.append(f"Experience: {resume.details.experience_json[:5]}")
            if resume.extracted_text:
                parts.append(f"Resume Excerpt:\n{resume.extracted_text[:1500]}")
            if parts:
                resume_context = "\nCandidate Resume Context:\n" + "\n".join(parts) + "\n"

        topic_line = f"- Requested Focus Topic: {focus_topic}\n" if focus_topic else ""
        return f"""
Generate Question #1 for a mock interview.
Candidate Profile:
- Name: {user.full_name}
- Target Role: {user.target_role}
- Experience Level: {user.experience_level}
- Interview Category: {category}
- Interview Type: {interview_type}
- Difficulty: {difficulty}
{topic_line}{resume_context}
Ask ONE realistic, focused interview question. Do not include the answer.

Return strictly a JSON object with keys:
- "topic": short topic label
- "question_text": single clear interview question
- "expected_rubric": {{"key_points": ["point 1", "point 2", "point 3"]}}
""".strip()

    @staticmethod
    def _build_evaluation_prompt(
        *,
        session: InterviewSession,
        question: InterviewQuestion,
        answer_text: str,
    ) -> str:
        rubric_points = (question.expected_rubric_json or {}).get("key_points") or []
        return f"""
Evaluate the candidate's answer for this {session.category} ({session.difficulty}) interview question.

Question ({question.topic}):
{question.question_text}

Expected Rubric Key Points:
{", ".join(str(p) for p in rubric_points) if rubric_points else "Accuracy, clarity, tradeoffs, structure"}

Candidate Answer:
{answer_text}

Return strictly a JSON object with keys:
- "score": number from 0 to 100
- "subscores": {{
    "technical_accuracy": number 0-100,
    "clarity": number 0-100,
    "depth": number 0-100,
    "structure": number 0-100
  }}
- "strengths": list of 2-3 concise strengths
- "improvements": list of 2-3 specific improvement points
- "ideal_answer": concise model answer (3-6 sentences)
- "ai_feedback": constructive coaching paragraph (2-3 sentences)
- "needs_followup": boolean (true if a follow-up probe would help verify depth or address gaps)
- "followup_angle": short description of what to probe next if needs_followup is true
""".strip()

    @staticmethod
    def _update_skill_metric(user_id: int, category: str, new_score: float) -> None:
        alias = {
            "Backend": "Backend / APIs",
            "Frontend": "Problem Solving",
        }
        skill_name = alias.get(category, category)
        metric = SkillMetric.query.filter_by(user_id=user_id, skill_name=skill_name).first()
        now = datetime.now(timezone.utc)
        if metric is None:
            metric = SkillMetric(
                user_id=user_id,
                skill_name=skill_name,
                category="Technical",
                avg_score=new_score,
                attempts_count=1,
                last_practiced_at=now,
            )
            db.session.add(metric)
        else:
            total = float(metric.avg_score) * metric.attempts_count + new_score
            metric.attempts_count += 1
            metric.avg_score = round(total / metric.attempts_count, 2)
            metric.last_practiced_at = now
