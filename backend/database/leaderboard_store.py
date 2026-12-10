"""
Leaderboard storage.

On Cloud Run (K_SERVICE is set) scores flow through the event pipeline:
    POST /api/scores -> Pub/Sub topic -> Cloud Function -> Firestore 'scores' collection
and GET /api/leaderboard reads straight from Firestore.

Locally, scores are written to and read from the SQLite/SQLAlchemy Leaderboard table,
so the app runs without any GCP credentials.
"""
import json
import os
from datetime import datetime, timezone
from functools import lru_cache

from sqlalchemy import desc
from sqlalchemy.orm import Session

from backend.database.models import Leaderboard

ON_CLOUD_RUN = bool(os.getenv("K_SERVICE"))

PROJECT_ID = os.getenv("GCP_PROJECT_ID", "premier-league-quiz-496917")
TOPIC_ID = os.getenv("PUBSUB_TOPIC_ID", "score-submitted")
SCORES_COLLECTION = os.getenv("FIRESTORE_COLLECTION", "scores")


@lru_cache
def _publisher():
    from google.cloud import pubsub_v1
    return pubsub_v1.PublisherClient()


@lru_cache
def _firestore():
    from google.cloud import firestore
    return firestore.Client(project=PROJECT_ID)


def _utc_now_iso() -> str:
    # Fixed-width format so timestamps sort correctly as strings in Firestore
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def submit_score(db: Session, payload: dict) -> str:
    """Store a score. Returns an id for the submission."""
    if ON_CLOUD_RUN:
        message = {**payload, "timestamp": _utc_now_iso(), "scenario": "cloud_run"}
        topic_path = _publisher().topic_path(PROJECT_ID, TOPIC_ID)
        # Block until Pub/Sub accepts the message so it isn't lost when the request ends
        return _publisher().publish(topic_path, json.dumps(message).encode("utf-8")).result(timeout=10)

    entry = Leaderboard(
        player_name=payload["player_name"],
        score=payload["score"],
        game_duration=payload.get("game_duration"),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return str(entry.id)


def top_scores(db: Session, limit: int) -> list[dict]:
    """Return the top scores, highest first (earliest submission wins ties)."""
    if ON_CLOUD_RUN:
        from google.cloud import firestore
        docs = (
            _firestore()
            .collection(SCORES_COLLECTION)
            .order_by("score", direction=firestore.Query.DESCENDING)
            .order_by("timestamp", direction=firestore.Query.ASCENDING)
            .limit(limit)
            .stream()
        )
        return [
            {"id": d.id, "player_name": d.get("player_name"), "score": d.get("score"), "timestamp": d.get("timestamp")}
            for d in docs
        ]

    rows = (
        db.query(Leaderboard)
        .order_by(desc(Leaderboard.score), Leaderboard.timestamp)
        .limit(limit)
        .all()
    )
    return [
        {"id": str(r.id), "player_name": r.player_name, "score": r.score, "timestamp": r.timestamp}
        for r in rows
    ]
