from datetime import UTC, datetime

from sqlalchemy.orm import Session

from backend.app.models import FounderReplyMap, PendingQuestion
from backend.app.services.action_log_service import ActionLogService


class HitlResumeWorkflow:
    def __init__(self, db: Session):
        self.db = db

    def process_reply(self, text: str, *, message_reference: str | None = None) -> dict:
        question = (
            self.db.query(PendingQuestion)
            .filter(PendingQuestion.status == "open")
            .order_by(PendingQuestion.created_at.asc())
            .first()
        )
        if question is None:
            return {"status": "no_pending_question"}
        question.status = "resolved"
        question.user_reply = text
        question.resolved_at = datetime.now(UTC)
        reply_map = FounderReplyMap(
            pending_question_id=question.id,
            inbound_channel="telegram",
            inbound_message_reference=message_reference,
            parsed_text=text,
            confidence=0.85,
        )
        self.db.add_all([question, reply_map])
        self.db.commit()
        ActionLogService(self.db).log(
            "founder_reply_mapped",
            contact_id=question.contact_id,
            cluster_id=question.cluster_id,
            thread_id=question.thread_id,
            payload={"reply": text, "pending_question_id": question.id},
        )
        return {"status": "resolved", "pending_question_id": question.id}
