# Premier League Quiz ⚽

A timed quiz game: you're shown a Premier League player and pick the team they play for. Scores go to a shared leaderboard.

Play: https://storage.googleapis.com/premier-league-quiz-assets/cloudrun/index.html

## How it plays
- 15-second rounds (`GAME_DURATION` in `frontend/src/utils/constants.js`)
- +5 for a correct answer, -5 for a wrong one
- Top-10 leaderboard with medals for the top 3

## Tech stack
- **Frontend:** React, Tailwind CSS, Axios, Lucide icons
- **Backend:** FastAPI, SQLAlchemy, Pydantic, Uvicorn
- **Data:** the Fantasy Premier League API (`bootstrap-static`, `fixtures`), loaded by a small ETL in `backend/utils/`
- **Cloud (GCP, free tier):** Cloud Run, Cloud Build, Artifact Registry, Pub/Sub, Cloud Functions, Firestore, Cloud Storage

## Architecture

```
Browser ──> Cloud Storage (static React build)
   │
   └──> Cloud Run (FastAPI container)
          ├─ players/teams: SQLite inside the container, reloaded from the FPL API on every startup
          ├─ POST /api/scores ──> Pub/Sub "score-submitted" ──> Cloud Function ──> Firestore "scores"
          └─ GET /api/leaderboard <── Firestore "scores"
```

- Scores take an event-driven path: the API publishes each one to Pub/Sub, and the Cloud Function
  (`cloud_functions/score_to_firestore`) writes it to Firestore.
- Everything stays within GCP's always-free limits.
- An earlier version used Cloud SQL (Postgres) behind a Serverless VPC Access connector. Both ran 24/7
  and billed hourly, so they were replaced with this setup.
- Locally (when `K_SERVICE` is unset), scores go to a SQLite `leaderboard` table instead, so the app
  runs without GCP credentials. The logic is in `backend/database/leaderboard_store.py`.

## Running locally

```bash
# Backend: http://localhost:8000 (API docs at /docs)
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m backend.main

# Frontend: http://localhost:3000
cd frontend
npm install
echo "REACT_APP_API_URL=http://localhost:8000" > .env
npm start
```

Backend environment variables (all optional, can go in a root `.env`):
- `DATABASE_URL`: defaults to SQLite at `backend/premier_league_quiz.db`; any SQLAlchemy URL works, e.g. Postgres
- `ALLOWED_ORIGINS`: comma-separated CORS origins, defaults to `http://localhost:3000`

Tables are created on startup, and player and team data is reloaded from the FPL API every time the backend starts.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/random-player` | Random player for a question |
| GET | `/api/get-teams` | Team ids and names for the answer options |
| GET | `/api/leaderboard?limit=10` | Top scores |
| POST | `/api/scores` | Submit a score (`player_name`, `score`, plus optional game stats) |
| GET | `/api/players`, `/api/player/{id}`, `/api/teams` | Full player and team data |
| GET | `/api/debug/database-info`, `/reset-database`, `/reset-scores` | Dev helpers (`reset-scores` is disabled on Cloud Run) |

## Deploying

```bash
# Backend -> Cloud Run
IMG=us-central1-docker.pkg.dev/premier-league-quiz-496917/quiz-repo/quiz-backend:<tag>
gcloud builds submit --region us-central1 --tag $IMG .
gcloud run deploy quiz-backend --region us-central1 --image $IMG

# Frontend -> Cloud Storage
cd frontend
REACT_APP_API_URL=https://quiz-backend-179002348931.us-central1.run.app \
PUBLIC_URL=https://storage.googleapis.com/premier-league-quiz-assets/cloudrun \
npm run build
gcloud storage rsync build gs://premier-league-quiz-assets/cloudrun --recursive
```

After a backend deploy, delete old image tags to stay under Artifact Registry's 0.5 GB of free storage.

---
Portfolio project by Ryan McGlynn. Player data comes from the public Fantasy Premier League API.
