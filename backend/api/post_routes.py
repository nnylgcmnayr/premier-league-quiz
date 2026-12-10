from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session

from backend.database.database import get_db
from backend.database import leaderboard_store
from backend.schemas.schemas import ScoreSubmission

router = APIRouter()


@router.post("/scores", response_model=dict)
async def submit_score(score_data: ScoreSubmission, db: Session = Depends(get_db)):
    """Submit a new score to the leaderboard"""
    # Validate score (reasonable bounds)
    if score_data.score < -500 or score_data.score > 500:
        raise HTTPException(status_code=400, detail="Invalid score range")

    payload = {
        "player_name": score_data.player_name.strip(),
        "score": score_data.score,
        "game_duration": score_data.game_duration,
        "correct_answers": score_data.correct_answers,
        "wrong_answers": score_data.wrong_answers,
        "total_questions": score_data.total_questions,
    }

    try:
        submission_id = leaderboard_store.submit_score(db, payload)
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error submitting score: {str(e)}")

    return {
        "message": "Score submitted successfully",
        "id": submission_id,
        "score": score_data.score,
        "correct_answers": score_data.correct_answers,
        "wrong_answers": score_data.wrong_answers,
        "total_questions": score_data.total_questions
    }
