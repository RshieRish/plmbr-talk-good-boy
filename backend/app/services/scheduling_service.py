from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from backend.app.models import Contact, NoResponseTask, Thread


class SchedulingService:
    def __init__(self, db: Session):
        self.db = db

    def schedule_no_response(self, contact: Contact, thread: Thread, *, days: int | None = None) -> NoResponseTask:
        if days is None:
            days = 5 if thread.role_track == "investor" else 2
        task = NoResponseTask(
            contact_id=contact.id,
            cluster_id=thread.cluster_id,
            thread_id=thread.id,
            role_track=thread.role_track,
            task_type="no_response",
            status="due",
            scheduled_for=datetime.now(UTC) + timedelta(days=days),
        )
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        return task
