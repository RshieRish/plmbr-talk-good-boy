from typing import Any

from sqlalchemy.orm import Session

from backend.app.models import ActionLog


class ActionLogService:
    def __init__(self, db: Session):
        self.db = db

    def log(
        self,
        action_type: str,
        *,
        contact_id: int | None = None,
        cluster_id: int | None = None,
        thread_id: int | None = None,
        payload: dict[str, Any] | None = None,
        status: str = "ok",
        error_text: str | None = None,
    ) -> ActionLog:
        row = ActionLog(
            contact_id=contact_id,
            cluster_id=cluster_id,
            thread_id=thread_id,
            action_type=action_type,
            action_payload_json=payload or {},
            result_status=status,
            error_text=error_text,
        )
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return row
