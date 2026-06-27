"""
Grading logic for trivia answers.

- MCQ: graded directly by string comparison (no LLM call needed).
- Open-ended: graded by the LLM, since answers won't match the expected
  string exactly.

Direct port of notebook cell 12 — no logic changes.
"""
import json

from app.groq_client import client, selected_model

GRADING_SYSTEM_PROMPT = """
You are grading short open-ended trivia answers about Alexandria/Egypt.
For each question, you'll get the question, the expected correct answer,
and the user's actual answer. Decide if the user's answer is correct —
be lenient about spelling, phrasing, and partial answers that capture the
key fact (e.g. "Qaitbay" should match "Citadel of Qaitbay").

Return ONLY valid JSON in this shape, one entry per question, in the same order given:

{
  "results": [
    {"id": 1, "is_correct": true, "feedback": "short, encouraging, 1 sentence"},
    {"id": 2, "is_correct": false, "feedback": "short, encouraging, 1 sentence, gently states the correct answer"}
  ]
}
"""


def grade_open_ended(open_ended_items: list, model: str = None) -> dict:
    """
    open_ended_items: list of {"id", "question", "correct_answer", "user_answer"}
    Returns {"results": [{"id", "is_correct", "feedback"}, ...]}
    """
    if not open_ended_items:
        return {"results": []}

    if model is None:
        model = selected_model

    items_block = "\n\n".join(
        f"Q{item['id']}: {item['question']}\n"
        f"Expected answer: {item['correct_answer']}\n"
        f"User's answer: {item['user_answer']}"
        for item in open_ended_items
    )

    try:
        response = client.chat.completions.create(
            model=model,
            max_tokens=800,
            temperature=0.3,
            messages=[
                {"role": "system", "content": GRADING_SYSTEM_PROMPT},
                {"role": "user", "content": items_block},
            ],
        )
    except Exception as e:
        return {"error": str(e), "results": []}

    raw = response.choices[0].message.content
    if "```json" in raw:
        raw = raw.split("```json")[1].split("```")[0].strip()
    elif "```" in raw:
        raw = raw.split("```")[1].split("```")[0].strip()

    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"raw": raw, "results": []}


def grade_mcq(question: dict, user_answer: str) -> bool:
    return user_answer.strip().lower() == question["correct_answer"].strip().lower()
