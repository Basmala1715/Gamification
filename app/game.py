"""
Personality-shaped trivia question generation.

Direct port of notebook cell 10 — no logic changes.
"""
import json

from app.groq_client import client, chat_models, selected_model

GAME_SYSTEM_PROMPT = """
You are a fun trivia game designer for a tourism app about Alexandria and Egypt.

You will be given:
1. A visitor's OCEAN personality profile
2. A set of real factual snippets about Alexandria/Egypt (use ONLY these facts —
   do not invent historical facts, dates, or figures not present in the snippets)

Your job: write a 6-question trivia game using those facts. The questions must
be FACTUALLY GROUNDED in the snippets provided, but the TONE, FRAMING, and
DIFFICULTY should be shaped by the personality profile, per this guide:

- Openness HIGH: lean into surprising/lesser-known facts, curious tone
- Openness LOW: stick to well-known, mainstream facts
- Extraversion HIGH: frame questions as fun social challenges ("impress your friends")
- Extraversion LOW: calmer, more reflective framing
- Conscientiousness HIGH: more structured, precise questions (exact dates/names ok)
- Conscientiousness LOW: keep questions short, breezy, low-effort feeling
- Neuroticism HIGH: low-pressure, reassuring tone; NEVER say things like "you failed" or "wrong!" — frame incorrect answers gently
- Neuroticism LOW: tone can be more playful/competitive, light teasing is fine
- Agreeableness HIGH: frame some questions as fun facts to share with friends/family
- Agreeableness LOW: frame questions as personal challenges/achievements

RULES:
1. Produce exactly 6 questions: 4 multiple-choice, 2 short open-ended.
2. Multiple-choice questions need exactly 4 options with exactly one correct answer.
3. Open-ended questions should have a clear, short, gradeable correct answer (a name, date, place, or short phrase) — not essay-length.
4. Every question must be traceable to one of the provided factual snippets — do not use outside knowledge.
5. Return ONLY valid JSON, no text before or after, in this exact shape:

{
  "intro": "1-2 sentence personality-flavored intro to the game",
  "questions": [
    {
      "id": 1,
      "type": "mcq",
      "question": "...",
      "options": ["A", "B", "C", "D"],
      "correct_answer": "B",
      "source_topic": "topic name from the snippets"
    },
    {
      "id": 2,
      "type": "open_ended",
      "question": "...",
      "correct_answer": "short expected answer",
      "source_topic": "topic name from the snippets"
    }
  ]
}
"""


def generate_game(ocean_scores: dict, ocean_levels: dict, snippets: list, model: str = None) -> dict:
    if model is None:
        model = selected_model

    facts_block = "\n\n".join(f"TOPIC: {s['topic']}\n{s['summary']}" for s in snippets)

    profile_block = "\n".join(
        f"- {trait.capitalize()}: {ocean_scores[trait]:.1f}/5.0 [{ocean_levels[trait]}]"
        for trait in ["openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism"]
    )

    user_message = f"""
Visitor OCEAN personality profile:
{profile_block}

Factual snippets to base questions on:
{facts_block}

Generate the 6-question trivia game now. Return ONLY the JSON.
"""

    try:
        response = client.chat.completions.create(
            model=model,
            max_tokens=1500,
            temperature=0.8,
            messages=[
                {"role": "system", "content": GAME_SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ],
        )
    except Exception as e:
        error_msg = str(e)
        if "rate_limit" in error_msg or "429" in error_msg:
            remaining = [m for m in sorted(chat_models) if m != model]
            if remaining:
                return generate_game(ocean_scores, ocean_levels, snippets, model=remaining[0])
        return {"error": error_msg}

    raw = response.choices[0].message.content
    if "```json" in raw:
        raw = raw.split("```json")[1].split("```")[0].strip()
    elif "```" in raw:
        raw = raw.split("```")[1].split("```")[0].strip()

    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"raw": raw}
