from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.db import get_db
from backend.app.models import Thread
from backend.app.schemas import ThreadModeRequest, ThreadOut
from backend.app.services.action_log_service import ActionLogService

router = APIRouter(prefix="/api/threads", tags=["threads"])


@router.get("", response_model=list[ThreadOut])
def list_threads(db: Session = Depends(get_db)) -> list[Thread]:
    return db.query(Thread).order_by(Thread.updated_at.desc()).all()


@router.get("/{thread_id}", response_model=ThreadOut)
def get_thread(thread_id: int, db: Session = Depends(get_db)) -> Thread:
    thread = db.get(Thread, thread_id)
    if thread is None:
        raise HTTPException(status_code=404, detail="Thread not found")
    return thread


@router.post("/{thread_id}/pause")
def pause_thread(thread_id: int, db: Session = Depends(get_db)) -> dict:
    thread = _get_thread(db, thread_id)
    thread.status = "paused"
    thread.paused_reason = "operator_console"
    db.add(thread)
    db.commit()
    log = ActionLogService(db).log(
        "thread_paused",
        contact_id=thread.contact_id,
        cluster_id=thread.cluster_id,
        thread_id=thread.id,
        payload={"source": "operator_console"},
    )
    return {"status": "paused", "thread_id": thread.id, "log_id": log.id}


@router.post("/{thread_id}/resume")
def resume_thread(thread_id: int, db: Session = Depends(get_db)) -> dict:
    thread = _get_thread(db, thread_id)
    thread.status = "active"
    thread.paused_reason = None
    db.add(thread)
    db.commit()
    log = ActionLogService(db).log(
        "thread_resumed",
        contact_id=thread.contact_id,
        cluster_id=thread.cluster_id,
        thread_id=thread.id,
        payload={"source": "operator_console"},
    )
    return {"status": "active", "thread_id": thread.id, "log_id": log.id}


@router.post("/{thread_id}/set-mode")
def set_thread_mode(thread_id: int, payload: ThreadModeRequest, db: Session = Depends(get_db)) -> dict:
    thread = _get_thread(db, thread_id)
    thread.automation_mode = payload.mode
    db.add(thread)
    db.commit()
    log = ActionLogService(db).log(
        "thread_mode_changed",
        contact_id=thread.contact_id,
        cluster_id=thread.cluster_id,
        thread_id=thread.id,
        payload={"mode": payload.mode},
    )
    return {"status": "mode_updated", "mode": payload.mode, "log_id": log.id}


def _get_thread(db: Session, thread_id: int) -> Thread:
    thread = db.get(Thread, thread_id)
    if thread is None:
        raise HTTPException(status_code=404, detail="Thread not found")
    return thread
