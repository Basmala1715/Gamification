"""
Optional interactive game demo — play the trivia game right from the
terminal, no React Native or deployed server needed.

Run with:
    python -m scripts.interactive_demo
or via:
    npm run demo
"""
from fastapi.testclient import TestClient

from app.main import app, interpret_score_local
from app.firebase_db import load_ocean_profile, db

test_client = TestClient(app)


def run_interactive_game(user_id: str = "my_test_user"):
    # Check there's a saved profile for this user (written by Agent 2).
    # If you're testing standalone, this seeds a fake profile so you
    # don't need Agent 2 running first — delete this seeding block once
    # both agents are wired together for real.
    profile = load_ocean_profile(user_id)
    if profile is None:
        print(f"⚠️  No saved profile found for '{user_id}'. Seeding a fake one for this test run.\n")
        fake_scores = {
            "openness": 4.0,
            "conscientiousness": 3.0,
            "extraversion": 4.5,
            "agreeableness": 3.5,
            "neuroticism": 2.0,
        }
        db.collection("users").document(user_id).set(
            {
                "ocean_scores": fake_scores,
                "ocean_levels": {t: interpret_score_local(v) for t, v in fake_scores.items()},
            }
        )

    print("=" * 60)
    print("Generating your personality-shaped trivia game...")
    print("(this fetches real Alexandria/Egypt sources + calls Groq, may take a few seconds)")
    print("=" * 60 + "\n")

    r = test_client.post("/game/new", json={"user_id": user_id})
    if r.status_code != 200:
        print(f"❌ Error {r.status_code}: {r.text}")
        return None

    game = r.json()
    session_id = game["session_id"]

    print(game.get("intro", ""))
    print()

    user_responses = []
    for q in game["questions"]:
        print("─" * 60)
        if q["type"] == "mcq":
            print(f"Q{q['id']}. {q['question']}")
            for opt in q["options"]:
                print(f"   {opt}")
        else:  # open_ended
            print(f"Q{q['id']} (short answer). {q['question']}")

        while True:
            ans = input("Your answer: ").strip()
            if ans:
                break
        user_responses.append({"id": q["id"], "answer": ans})
        print()

    print("─" * 60)
    print("Grading your answers...\n")

    r2 = test_client.post("/game/grade", json={"session_id": session_id, "answers": user_responses})
    if r2.status_code != 200:
        print(f"❌ Error {r2.status_code}: {r2.text}")
        return None

    graded = r2.json()

    print("=" * 60)
    print(f"   🎮  RESULTS: {graded['score']} / {graded['total']}")
    print("=" * 60 + "\n")

    for res in graded["results"]:
        mark = "✅" if res["is_correct"] else "❌"
        print(f"{mark} Q{res['id']} — correct answer: {res['correct_answer']}")
        if "feedback" in res:
            print(f"   {res['feedback']}")
        print()

    return graded


if __name__ == "__main__":
    run_interactive_game()
