"""
FastAPI app — Alexandria Personality-Shaped Trivia Game API.

Endpoints:

| Method | Endpoint                   | Purpose                                              |
|--------|-----------------------------|-------------------------------------------------------|
| POST   | /game/new                  | Generate a new personality-shaped quiz for a user_id |
| POST   | /game/grade                | Submit answers → get per-question results + score   |
| GET    | /game/history/{user_id}    | Past game sessions for a user                        |
| GET    | /health                    | Liveness check                                       |

This notebook/service does NOT run the personality quiz itself — it
assumes the user already has a saved OCEAN profile from Agent 2. If no
profile exists yet, /game/new returns a clear 404 asking the user to
take the quiz first.

Run locally with:
    uvicorn app.main:app --reload --port 8000

or via:
    npm run dev
"""
from typing import List

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.firebase_db import (
    load_ocean_profile,
    save_game_session,
    update_game_session_score,
    get_game_history,
    db,
)
from app.fact_fetcher import fetch_website_snippets
from app.game import generate_game
from app.grading import grade_open_ended, grade_mcq
from app.groq_client import selected_model

app = FastAPI(title="Alexandria Personality-Shaped Trivia Game API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # narrow this to your React Native app's domain in production
    allow_methods=["*"],
    allow_headers=["*"],
)


class NewGameRequest(BaseModel):
    user_id: str


class AnswerItem(BaseModel):
    id: int
    answer: str


class GradeRequest(BaseModel):
    session_id: str
    answers: List[AnswerItem]


def interpret_score_local(score: float) -> str:
    if score >= 3.5:
        return "High"
    elif score >= 2.5:
        return "Medium"
    return "Low"


def _strip_answers_for_client(questions: list) -> list:
    """Removes correct_answer/source_topic before sending questions to the frontend."""
    public = []
    for q in questions:
        clean = {"id": q["id"], "type": q["type"], "question": q["question"]}
        if q["type"] == "mcq":
            clean["options"] = q["options"]
        public.append(clean)
    return public


@app.post("/game/new")
def new_game(payload: NewGameRequest):
    profile = load_ocean_profile(payload.user_id)
    if profile is None:
        raise HTTPException(
            status_code=404,
            detail="No personality profile found for this user. Take the personality quiz first.",
        )

    ocean_scores = profile["ocean_scores"]
    ocean_levels = profile.get("ocean_levels") or {
        t: interpret_score_local(v) for t, v in ocean_scores.items()
    }

    snippets = fetch_website_snippets(n_sources=6)
    if not snippets:
        raise HTTPException(status_code=503, detail="Could not fetch reference facts right now. Try again shortly.")

    game = generate_game(ocean_scores, ocean_levels, snippets)
    if "questions" not in game:
        raise HTTPException(status_code=502, detail=f"Game generation failed: {game}")

    session_id = save_game_session(payload.user_id, game["questions"])

    return {
        "session_id": session_id,
        "intro": game.get("intro", ""),
        "questions": _strip_answers_for_client(game["questions"]),
    }


@app.post("/game/grade")
def grade_game(payload: GradeRequest):
    doc_ref = db.collection("game_sessions").document(payload.session_id)
    snapshot = doc_ref.get()
    if not snapshot.exists:
        raise HTTPException(status_code=404, detail="Session not found.")

    session = snapshot.to_dict()
    questions = {q["id"]: q for q in session["questions"]}
    user_answers = {a.id: a.answer for a in payload.answers}

    results = []
    open_ended_to_grade = []

    for qid, q in questions.items():
        user_answer = user_answers.get(qid, "")
        if q["type"] == "mcq":
            is_correct = grade_mcq(q, user_answer)
            results.append(
                {
                    "id": qid,
                    "is_correct": is_correct,
                    "correct_answer": q["correct_answer"],
                }
            )
        else:
            open_ended_to_grade.append(
                {
                    "id": qid,
                    "question": q["question"],
                    "correct_answer": q["correct_answer"],
                    "user_answer": user_answer,
                }
            )

    if open_ended_to_grade:
        graded = grade_open_ended(open_ended_to_grade)
        graded_by_id = {r["id"]: r for r in graded.get("results", [])}
        for item in open_ended_to_grade:
            qid = item["id"]
            g = graded_by_id.get(qid, {"is_correct": False, "feedback": "Could not grade this answer."})
            results.append(
                {
                    "id": qid,
                    "is_correct": g["is_correct"],
                    "feedback": g.get("feedback", ""),
                    "correct_answer": questions[qid]["correct_answer"],
                }
            )

    results.sort(key=lambda r: r["id"])
    score = sum(1 for r in results if r["is_correct"])
    total = len(results)

    update_game_session_score(payload.session_id, score, total, session["questions"])

    return {"score": score, "total": total, "results": results}


@app.get("/game/history/{user_id}")
def game_history(user_id: str):
    return {"sessions": get_game_history(user_id)}


@app.get("/health")
def health():
    return {"status": "ok", "model": selected_model}
