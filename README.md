# Alexandria Trivia Game API — Personality-Shaped

FastAPI service that generates a personality-shaped Alexandria/Egypt trivia
game, grades answers, and saves sessions to Firebase. Converted from the
Colab notebook for a normal VS Code project, ready to deploy so it runs
all day instead of only while a notebook cell is executing.

## Project structure

```
trivia-game-agent/
├── app/
│   ├── __init__.py
│   ├── config.py        # env/secrets loading (.env locally, Render env vars in prod)
│   ├── groq_client.py    # Groq client + chat model discovery/selection
│   ├── firebase_db.py    # Firestore connection + profile/session DB helpers
│   ├── fact_fetcher.py   # scrapes curated Alexandria/Egypt sites for factual grounding
│   ├── game.py            # personality-shaped question generation
│   ├── grading.py         # MCQ string-match + LLM grading for open-ended answers
│   └── main.py             # FastAPI app + routes
├── scripts/
│   └── interactive_demo.py  # optional CLI demo (was notebook cells 16/17)
├── requirements.txt
├── package.json           # npm scripts wrapping the Python service
├── render.yaml            # one-click Render deploy blueprint
├── .env.example
└── .gitignore
```

## The fastest free way to keep this running all day: Render

Render's free web service tier is the best fit here — no credit card,
deploys straight from a Git repo, and gives you a public HTTPS URL your
React Native app can call directly (no ngrok needed at all once deployed).

**The honest tradeoff**: Render's free tier spins a service down after
**15 minutes with no incoming requests**, and the next request triggers a
**30–60 second cold start** while it wakes back up. It is not truly "always
warm" for $0 — but it *is* always reachable, 24/7, for free; it just naps
between requests and wakes up automatically. For a grad-project defense or
normal testing traffic this is almost always fine. If you want to eliminate
the nap entirely, see the "optional keep-alive" section below — it's also
free.

### Step-by-step deploy

1. **Push this project to a GitHub repo** (a new repo, or a folder inside
   your existing monorepo — either works, just point Render at the right
   root directory in step 3).

2. **Sign up at [render.com](https://render.com)** with GitHub — no card
   required.

3. **New + → Blueprint**, then select your repo. Render will detect
   `render.yaml` automatically and pre-fill the service config (build
   command, start command, free plan). If you'd rather not use the
   blueprint, **New + → Web Service** also works — just set:
   - Build command: `pip install -r requirements.txt`
   - Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Instance type: **Free**

4. **Add your environment variables** in the dashboard (Settings →
   Environment) — `render.yaml` declares the variable *names* but never
   their secret values, so you fill these in yourself:
   - `GROQ_API_KEY`
   - `FIREBASE_CREDENTIALS_JSON` — paste your entire service-account JSON
     **minified to one line**. Quick way to do that locally:
     ```bash
     python3 -c "import json;print(json.dumps(json.load(open('serviceAccount.json'))))"
     ```
     Copy that single-line output as the env var value.

5. **Deploy.** Render builds and gives you a URL like
   `https://alexandria-trivia-game-api.onrender.com`. Test it:
   ```bash
   curl https://alexandria-trivia-game-api.onrender.com/health
   ```
   First hit after a build/cold start takes ~30-60s — that's expected.

6. **Point your React Native app at that URL** instead of an ngrok tunnel.
   It's stable and permanent (unlike ngrok's URL, which changes every time
   you restart the notebook), so you only need to do this once.

That's it — the API now runs all day, every day, for free. It just goes
quiet after 15 idle minutes and wakes itself up on the next request.

### Optional: eliminate the cold-start nap (still free)

If you want the service to never go fully idle (e.g. so your defense demo
or a teammate's first request is never slow), ping it every ~10 minutes
with a free uptime monitor:

1. Sign up at [UptimeRobot](https://uptimerobot.com) (free tier: up to 50
   monitors, 5-minute interval).
2. Add a new HTTP(s) monitor pointed at `https://your-service.onrender.com/health`.
3. Set the check interval to 5 minutes.

This keeps the service receiving traffic often enough that it never hits
the 15-minute idle window, at no cost. (Render's docs note this isn't an
"officially recommended" pattern, but it's a common, harmless, free
workaround, and well within free-tier limits since 750 free instance hours
are far more than 24/7 usage for one service needs in a month.)

## What changed vs. the notebook

- **Secrets**: `get_secret()` (Colab `userdata`/`getpass`) → `.env` locally
  via `python-dotenv`, or Render's Environment tab in production.
- **ngrok**: removed entirely — Render gives you a permanent public HTTPS
  URL directly, so no tunnel is needed once deployed. (Kept optional in
  `.env.example` if you still want a quick local tunnel for device testing
  before deploying.)
- **`!pip install`** → `requirements.txt`.
- **Firebase code**: unchanged in behavior — still the same Firestore reads
  and writes — but isolated in `app/firebase_db.py` so a future Postgres
  migration (matching Agent 2) only touches one file.
- **Duplicate test cells** (16 and 17 in the notebook were identical except
  for the test user_id) → merged into one `scripts/interactive_demo.py`.
- **Everything else** (fact-fetching/HTML extraction, the personality-shaped
  question generation prompt, grading logic, FastAPI routes) is a 1:1 port —
  no logic changes. Verified locally with mocked Groq/Firebase calls:
  health check, 404s for unknown users/sessions, history endpoint, MCQ
  grading (case/whitespace-insensitive), HTML fact-extraction (meta
  description preferred, paragraph fallback, script-tag stripping), and
  Arabic-text detection all behave identically to the original notebook.

## Running locally

```bash
cd trivia-game-agent
cp .env.example .env   # fill in GROQ_API_KEY and FIREBASE_CREDENTIALS_JSON
npm run setup            # creates .venv and pip installs requirements.txt
npm run dev               # uvicorn with --reload, on http://localhost:8000
npm run demo              # play the trivia game from the terminal
```

Or directly with Python:
```bash
source .venv/bin/activate
uvicorn app.main:app --reload --port 8000
python -m scripts.interactive_demo
```

## Endpoints

| Method | Endpoint                | Request body                          | Response                                |
|--------|--------------------------|-----------------------------------------|--------------------------------------------|
| POST   | `/game/new`              | `{user_id}`                             | `{session_id, intro, questions}`            |
| POST   | `/game/grade`            | `{session_id, answers: [{id, answer}]}` | `{score, total, results}`                   |
| GET    | `/game/history/{user_id}`| —                                       | `{sessions: [...]}`                          |
| GET    | `/health`                | —                                       | `{status, model}`                            |

## Dependency note

`/game/new` reads OCEAN profiles written by **Agent 2** (the personality/
recommendation API) from the same Firebase project. If Agent 2 hasn't saved
a profile for a `user_id` yet, this API returns a clear 404 asking the user
to take the personality quiz first — same behavior as the original notebook.
