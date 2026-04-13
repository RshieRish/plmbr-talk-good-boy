from typing import Any

from sqlalchemy.orm import Session

from backend.app.models import Message, PendingQuestion, Thread
from backend.app.services.action_log_service import ActionLogService
from backend.app.services.classification_service import ClassificationService
from backend.app.services.contact_resolution_service import ContactResolutionService
from backend.app.services.investor_policy_service import InvestorPolicyService
from backend.app.services.sales_policy_service import SalesPolicyService
from backend.app.services.scheduling_service import SchedulingService


def _get(payload: Any, key: str, default: Any = None) -> Any:
    if isinstance(payload, dict):
        return payload.get(key, default)
    return getattr(payload, key, default)


class InboundEmailWorkflow:
    def __init__(self, db: Session):
        self.db = db

    def process(self, payload: Any) -> dict:
        external_message_id = _get(payload, "external_message_id")
        if external_message_id:
            existing = self.db.query(Message).filter(Message.external_message_id == external_message_id).first()
            if existing:
                return {"status": "duplicate", "message_id": existing.id}
        sender_email = _get(payload, "sender_email")
        subject = _get(payload, "subject")
        body = _get(payload, "body_text", "") or ""
        decision = ClassificationService().classify(email=sender_email, subject=subject, body_text=body)
        resolved = ContactResolutionService(self.db).resolve_or_create(
            email=sender_email,
            display_name=_get(payload, "sender_name"),
            role_track=decision.role_track,
            source="inkbox",
        )
        thread = self._thread_for(resolved.contact.id, resolved.cluster.id, decision.role_track, subject, _get(payload, "external_thread_id"))
        message = Message(
            thread_id=thread.id,
            cluster_id=resolved.cluster.id,
            channel="email",
            direction="inbound",
            provider_source="inkbox",
            external_message_id=external_message_id,
            subject=subject,
            body_text=body,
            sender_name=_get(payload, "sender_name"),
            sender_email=sender_email.lower(),
            recipient_json=_get(payload, "recipients", []) or [],
            cc_json=_get(payload, "cc", []) or [],
        )
        self.db.add(message)
        self.db.commit()
        ActionLogService(self.db).log(
            "inbound_email_processed",
            contact_id=resolved.contact.id,
            cluster_id=resolved.cluster.id,
            thread_id=thread.id,
            payload={"decision": decision.__dict__},
        )
        if decision.needs_user_input:
            question = PendingQuestion(
                contact_id=resolved.contact.id,
                cluster_id=resolved.cluster.id,
                thread_id=thread.id,
                question_type="blocked_decision",
                question_text=f"What should I say to {resolved.contact.full_name}?",
                context_snapshot_json=decision.__dict__,
                suggested_options_json=["send deck", "pause", "follow up later"],
            )
            self.db.add(question)
            self.db.commit()
            return {"status": "needs_founder", "question_id": question.id}
        if decision.intent == "hard_pass" and thread.role_track == "investor":
            from backend.app.models import ContactState

            state = (
                self.db.query(ContactState)
                .filter(ContactState.contact_id == resolved.contact.id, ContactState.cluster_id == resolved.cluster.id)
                .first()
            )
            if state is None:
                state = ContactState(contact_id=resolved.contact.id, cluster_id=resolved.cluster.id, role_track="investor")
            state.hard_pass = True
            self.db.add(state)
            self.db.commit()
            return InvestorPolicyService(self.db).handle_hard_pass(resolved.contact, thread, state)
        if thread.role_track == "investor":
            result = InvestorPolicyService(self.db).send_followup(resolved.contact, thread, reason="inbound_email")
            return {"status": "auto_replied", "track": "investor", "result": result}
        SchedulingService(self.db).schedule_no_response(resolved.contact, thread)
        return {"status": "processed", "recommended_action": decision.recommended_action}

    def _thread_for(
        self,
        contact_id: int,
        cluster_id: int,
        role_track: str,
        subject: str | None,
        external_thread_id: str | None,
    ) -> Thread:
        query = self.db.query(Thread)
        if external_thread_id:
            thread = query.filter(Thread.external_thread_id == external_thread_id).first()
            if thread:
                return thread
        thread = query.filter(Thread.cluster_id == cluster_id, Thread.role_track == role_track).first()
        if thread:
            return thread
        thread = Thread(
            contact_id=contact_id,
            cluster_id=cluster_id,
            role_track=role_track,
            channel_type="email",
            provider_source="inkbox",
            external_thread_id=external_thread_id,
            subject=subject,
            status="active",
        )
        self.db.add(thread)
        self.db.commit()
        self.db.refresh(thread)
        return thread
