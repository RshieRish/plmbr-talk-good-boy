from typing import Any

from sqlalchemy.orm import Session

from backend.app.models import CallLog, Contact, Thread
from backend.app.services.action_log_service import ActionLogService
from backend.app.services.contact_resolution_service import ContactResolutionService


def _get(payload: Any, key: str, default: Any = None) -> Any:
    if isinstance(payload, dict):
        return payload.get(key, default)
    return getattr(payload, key, default)


class OutboundCallWorkflow:
    def __init__(self, db: Session):
        self.db = db

    def process_result(self, payload: Any) -> dict:
        contact = None
        thread = None
        if _get(payload, "contact_email"):
            resolved = ContactResolutionService(self.db).resolve_or_create(
                email=_get(payload, "contact_email"),
                display_name=_get(payload, "contact_name"),
                role_track="sales",
                source="call",
            )
            contact = resolved.contact
            thread = (
                self.db.query(Thread)
                .filter(Thread.contact_id == contact.id)
                .order_by(Thread.updated_at.desc())
                .first()
            )
        call = CallLog(
            contact_id=contact.id if isinstance(contact, Contact) else None,
            cluster_id=thread.cluster_id if thread else None,
            thread_id=thread.id if thread else None,
            role_track=thread.role_track if thread else "unknown",
            external_call_id=_get(payload, "external_call_id"),
            outcome=_get(payload, "outcome", "completed"),
            transcript=_get(payload, "transcript"),
            summary=_get(payload, "summary") or _get(payload, "transcript"),
        )
        self.db.add(call)
        self.db.commit()
        self.db.refresh(call)
        ActionLogService(self.db).log(
            "call_result_processed",
            contact_id=call.contact_id,
            cluster_id=call.cluster_id,
            thread_id=call.thread_id,
            payload={"outcome": call.outcome},
        )
        return {"status": "processed", "call_id": call.id}
