"""Tests for the Gemini-powered AI Interviewer module."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from google import genai

from app import create_app
from app.extensions import db
from app.models import InterviewAnswer, InterviewQuestion, InterviewResult, InterviewSession


@pytest.fixture()
def app_factory():
    def _make(gemini_key: str | None = None):
        app = create_app("testing")
        app.config["GEMINI_API_KEY"] = gemini_key
        app.config["GEMINI_MODEL"] = "gemini-2.5-flash"
        with app.app_context():
            db.create_all()
        return app

    return _make


def _register_and_login(client, email="candidate@example.edu"):
    return client.post(
        "/api/auth/register",
        json={
            "full_name": "Kiran Rao",
            "email": email,
            "password": "StrongPassword123!",
            "target_role": "Backend Engineer",
            "experience_level": "Final Year / New Grad",
        },
    )


def test_missing_or_placeholder_gemini_key_shows_clear_error(app_factory):
    for bad_key in (None, "", "replace-with-your-gemini-api-key"):
        app = app_factory(bad_key)
        with app.app_context():
            with app.test_client() as client:
                _register_and_login(client)

                status = client.get("/api/interviews/status")
                assert status.status_code == 200
                s_data = status.get_json()
                assert s_data["gemini_configured"] is False
                assert "GEMINI_API_KEY" in s_data["message"]
                assert "replace-with-" not in str(s_data)

                page = client.get("/interview")
                assert page.status_code == 200
                html = page.get_data(as_text=True)
                assert 'id="gemini-config-alert"' in html
                assert "replace-with-your-gemini-api-key" not in html

                count_before = InterviewSession.query.count()
                start = client.post(
                    "/api/interviews/start",
                    json={"category": "DSA Coding", "difficulty": "Medium", "total_questions": 3},
                )
                assert start.status_code == 503
                assert "GEMINI_API_KEY" in start.get_json()["error"]
                assert InterviewSession.query.count() == count_before

            db.session.remove()
            db.drop_all()


def test_full_ai_interview_flow_with_followups_and_results(app_factory, monkeypatch):
    fake_secret = "AIzaSyTestFakeKeyDoNotExposeInHTML"
    app = app_factory(fake_secret)

    # Mock google.genai.Client to return deterministic JSON responses in sequence
    responses = [
        # 1. Question 1 generation
        {
            "topic": "Hash Maps & Collision Handling",
            "question_text": "How does a hash map handle collisions, and what is the worst-case lookup complexity?",
            "expected_rubric": {"key_points": ["chaining vs open addressing", "O(1) avg vs O(n) worst", "load factor"]},
        },
        # 2. Answer 1 evaluation (triggers adaptive follow-up)
        {
            "score": 78,
            "subscores": {"technical_accuracy": 80, "clarity": 82, "depth": 74, "structure": 76},
            "strengths": ["Explained O(1) average lookup clearly"],
            "improvements": ["Mention load factor resizing threshold"],
            "ideal_answer": "Hash maps resolve collisions via chaining or open addressing and resize when load factor exceeds ~0.75.",
            "ai_feedback": "Good core intuition; expand on rehashing cost and load factor.",
            "needs_followup": True,
            "followup_angle": "Probe amortized O(1) resizing and load factor tradeoffs",
        },
        # 3. Question 2 adaptive follow-up
        {
            "topic": "Amortized Resizing & Load Factor",
            "difficulty": "Medium",
            "is_followup": True,
            "question_text": "Following up on your answer: why is resizing a hash table considered amortized O(1), and what happens if the load factor is too high?",
            "expected_rubric": {"key_points": ["doubling capacity", "amortized analysis", "probe length"]},
        },
        # 4. Answer 2 evaluation
        {
            "score": 88,
            "subscores": {"technical_accuracy": 90, "clarity": 88, "depth": 86, "structure": 88},
            "strengths": ["Clear amortized doubling explanation", "Connected load factor to collision chains"],
            "improvements": ["Contrast linear probing clustering"],
            "ideal_answer": "Doubling capacity copies n elements once every n insertions, giving O(1) amortized cost.",
            "ai_feedback": "Strong follow-up response with accurate complexity reasoning.",
            "needs_followup": False,
            "followup_angle": "",
        },
        # 5. Final summary synthesis
        {
            "strengths": ["Strong hash table fundamentals", "Clear complexity analysis"],
            "weaknesses": ["Discuss open-addressing clustering tradeoffs earlier"],
            "recommendations": ["Practice concurrency-safe hash map designs"],
            "summary_text": "Solid backend technical interview showing strong complexity reasoning across follow-ups.",
        },
    ]

    captured_prompts: list[str] = []

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            captured_prompts.append(contents)
            payload = responses.pop(0)
            # Wrap one response in markdown fences to test GeminiClient fence stripping
            text = f"```json\n{json.dumps(payload)}\n```" if len(captured_prompts) == 1 else json.dumps(payload)
            return SimpleNamespace(text=text)

    class FakeClient:
        def __init__(self, api_key):
            assert api_key == fake_secret
            self.models = FakeModels()

    monkeypatch.setattr(genai, "Client", FakeClient)

    with app.app_context():
        with app.test_client() as client:
            _register_and_login(client)

            # Status never exposes secret key
            st = client.get("/api/interviews/status").get_json()
            assert st["gemini_configured"] is True
            assert fake_secret not in json.dumps(st)

            # Page HTML never exposes secret key
            page_html = client.get("/interview").get_data(as_text=True)
            assert fake_secret not in page_html

            # Start 2-question interview -> asks only Question #1
            start_res = client.post(
                "/api/interviews/start",
                json={
                    "category": "DSA Coding",
                    "interview_type": "technical",
                    "difficulty": "Medium",
                    "total_questions": 2,
                    "focus_topic": "Hash Maps",
                },
            )
            assert start_res.status_code == 201
            state = start_res.get_json()
            session_id = state["session"]["id"]
            q1 = state["current_question"]
            assert q1["question_order"] == 1
            assert "expected_rubric" not in q1
            assert InterviewQuestion.query.filter_by(session_id=session_id).count() == 1

            # Submit Answer 1 -> evaluates + generates adaptive Question #2 follow-up
            ans1 = client.post(
                f"/api/interviews/{session_id}/answer",
                json={
                    "question_id": q1["id"],
                    "answer_text": "Hash maps use buckets and chaining to achieve O(1) average lookup and O(n) worst-case when all keys collide.",
                    "time_taken_sec": 75,
                },
            )
            assert ans1.status_code == 200
            a1_data = ans1.get_json()
            assert a1_data["evaluation"]["score"] == 78.0
            assert a1_data["is_final_question"] is False
            q2 = a1_data["next_question"]
            assert q2["question_order"] == 2
            assert q2["is_followup"] is True

            # Submit Answer 2 -> evaluates + completes session + persists InterviewResult
            ans2 = client.post(
                f"/api/interviews/{session_id}/answer",
                json={
                    "question_id": q2["id"],
                    "answer_text": "Doubling capacity spreads the O(n) rehash copy across n insertions, yielding amortized O(1). High load factor increases collision chains.",
                    "time_taken_sec": 90,
                },
            )
            assert ans2.status_code == 200
            a2_data = ans2.get_json()
            assert a2_data["is_final_question"] is True
            assert a2_data["result"]["overall_score"] == 83.0
            assert a2_data["result"]["verdict"] == "Hire Ready"
            assert InterviewAnswer.query.count() == 2
            assert InterviewResult.query.count() == 1

            # Cross-user IDOR isolation check
            client.post("/api/auth/logout")
            _register_and_login(client, email="other@example.edu")
            assert client.get(f"/api/interviews/{session_id}").status_code == 404
            assert (
                client.post(
                    f"/api/interviews/{session_id}/answer",
                    json={"answer_text": "Unauthorized attempt here"},
                ).status_code
                == 404
            )

        db.session.remove()
        db.drop_all()
