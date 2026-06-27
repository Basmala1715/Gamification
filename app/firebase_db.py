"""
Firebase Firestore connection + DB helpers.

⚠️ Per the graduation project's backend plan, this agent is slated to
migrate from Firestore to PostgreSQL just like Agent 2. Keeping the
Firestore calls isolated in this one module (rather than scattered
through main.py) is what makes that swap easy later: only this file
needs to change, since the rest of the app only ever calls
`load_ocean_profile`, `save_game_session`, `update_game_session_score`,
and `get_game_history`.

This MUST point at the same Firebase project that Agent 2 (the
personality/recommendation API) writes OCEAN profiles to.
"""
import json
import uuid
from datetime import datetime, timezone

import firebase_admin
from firebase_admin import credentials, firestore

from app.config import FIREBASE_CREDENTIALS_JSON

cred_dict = json.loads(FIREBASE_CREDENTIALS_JSON)
cred = credentials.Certificate(cred_dict)

if not firebase_admin._apps:
    firebase_admin.initialize_app(cred)

db = firestore.client()
print("✅ Firebase Firestore connected.")
print(f"   Project: {cred_dict.get('project_id')}")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_ocean_profile(user_id: str):
    """Reads the OCEAN profile saved by Agent 2. Returns None if not found."""
    snapshot = db.collection("users").document(user_id).get()
    return snapshot.to_dict() if snapshot.exists else None


def save_game_session(user_id: str, questions: list, score: int = None, total: int = None) -> str:
    """Saves a generated (and optionally graded) game session. Returns the session_id."""
    session_id = str(uuid.uuid4())
    db.collection("game_sessions").document(session_id).set(
        {
            "user_id": user_id,
            "questions": questions,
            "score": score,
            "total": total,
            "created_at": now_iso(),
        }
    )
    return session_id


def update_game_session_score(session_id: str, score: int, total: int, graded_questions: list) -> None:
    db.collection("game_sessions").document(session_id).update(
        {
            "score": score,
            "total": total,
            "questions": graded_questions,
            "graded_at": now_iso(),
        }
    )


def get_game_history(user_id: str, limit: int = 20) -> list:
    query = (
        db.collection("game_sessions")
        .where("user_id", "==", user_id)
        .order_by("created_at", direction=firestore.Query.DESCENDING)
        .limit(limit)
    )
    return [doc.to_dict() | {"session_id": doc.id} for doc in query.stream()]
