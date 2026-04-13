from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.db import get_db
from backend.app.models import ActionLog, PendingQuestion
from backend.app.schemas import ActionLogOut, PendingQuestionOut

router = APIRouter(prefix="/api", tags=["logs"])


@router.get("/action-logs", response_model=list[ActionLogOut])
def list_action_logs(db: Session = Depends(get_db)) -> list[ActionLog]:
    return db.query(ActionLog).order_by(ActionLog.created_at.desc()).limit(100).all()


@router.get("/pending-questions", response_model=list[PendingQuestionOut])
def list_pending_questions(db: Session = Depends(get_db)) -> list[PendingQuestion]:
    return db.query(PendingQuestion).order_by(PendingQuestion.created_at.desc()).all()
