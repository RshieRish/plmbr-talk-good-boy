from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from backend.app.models import ContactState, Message, Thread
from backend.app.services.action_log_service import ActionLogService
from backend.app.services.classification_service import ClassificationService
from backend.app.services.contact_resolution_service import ContactResolutionService


def _get(payload: Any, key: str, default: Any = None) -> Any:
    if isinstance(payload, dict):
        return payload.get(key, default)
    return getattr(payload, key, default)


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


class GmailBackfillWorkflow:
    def __init__(self, db: Session):
        self.db = db

    def import_history(self, messages: list[Any]) -> dict:
        states: list[ContactState] = []
        imported = 0
        for payload in messages:
            sender_email = _get(payload, "sender_email")
            sender_name = _get(payload, "sender_name")
            subject = _get(payload, "subject")
            body = _get(payload, "body_text", "") or ""
            decision = ClassificationService().classify(
                email=sender_email,
                subject=subject,
                body_text=body,
            )
            resolved = ContactResolutionService(self.db).resolve_or_create(
                email=sender_email,
                display_name=sender_name,
                role_track=decision.role_track,
                source="gmail_backfill",
            )
            thread = self._thread_for(resolved.contact.id, resolved.cluster.id, decision.role_track, subject)
            message = Message(
                thread_id=thread.id,
                cluster_id=resolved.cluster.id,
                channel="email",
                direction=_get(payload, "direction", "inbound"),
                provider_source="gmail",
                external_message_id=_get(payload, "external_message_id"),
                subject=subject,
                body_text=body,
                sender_name=sender_name,
                sender_email=sender_email.lower(),
                recipient_json=_get(payload, "recipients", []) or [],
                cc_json=_get(payload, "cc", []) or [],
                sent_at=_parse_dt(_get(payload, "sent_at")),
                received_at=_parse_dt(_get(payload, "received_at")),
            )
            self.db.add(message)
            if message.direction == "inbound":
                thread.last_inbound_at = message.received_at or message.sent_at
            else:
                thread.last_outbound_at = message.sent_at
            thread.last_message_at = message.received_at or message.sent_at
            thread.thread_summary = self._summary(thread.thread_summary, subject, body)
            self.db.add(thread)
            self.db.commit()
            state = self._update_state(resolved.contact.id, resolved.cluster.id, decision, body, subject)
            if state not in states:
                states.append(state)
            imported += 1
            ActionLogService(self.db).log(
                "gmail_history_imported",
                contact_id=resolved.contact.id,
                cluster_id=resolved.cluster.id,
                thread_id=thread.id,
                payload={"external_message_id": message.external_message_id, "decision": decision.__dict__},
            )
        return {
            "imported_messages": imported,
            "states": states,
            "action_log_count": ActionLogService(self.db).db.query(__import__("backend.app.models", fromlist=["ActionLog"]).ActionLog).count(),
        }

    def _thread_for(self, contact_id: int, cluster_id: int, role_track: str, subject: str | None) -> Thread:
        thread = (
            self.db.query(Thread)
            .filter(Thread.cluster_id == cluster_id, Thread.role_track == role_track)
            .order_by(Thread.updated_at.desc())
            .first()
        )
        if thread:
            return thread
        thread = Thread(
            contact_id=contact_id,
            cluster_id=cluster_id,
            role_track=role_track,
            channel_type="email",
            provider_source="gmail",
            subject=subject,
            status="active",
        )
        self.db.add(thread)
        self.db.commit()
        self.db.refresh(thread)
        return thread

    def _update_state(
        self,
        contact_id: int,
        cluster_id: int,
        decision,
        body: str,
        subject: str | None,
    ) -> ContactState:
        state = (
            self.db.query(ContactState)
            .filter(ContactState.contact_id == contact_id, ContactState.cluster_id == cluster_id)
            .first()
        )
        if state is None:
            state = ContactState(contact_id=contact_id, cluster_id=cluster_id, role_track=decision.role_track)
        state.current_stage = decision.stage
        state.current_intent = decision.intent
        state.confidence = decision.confidence
        state.risk_level = decision.risk_level
        state.next_recommended_action = decision.recommended_action
        text = f"{subject or ''} {body}".lower()
        if decision.intent == "hard_pass":
            state.hard_pass = True
            state.next_recommended_action = "one_time_intro_ask"
        if decision.intent == "soft_pass":
            state.soft_pass = True
            state.nurture_status = "nurture"
        if "deck" in text:
            state.last_action = "deck_mentioned"
        if "meet" in text or "calendar" in text:
            state.meeting_status = "mentioned"
        self.db.add(state)
        self.db.commit()
        self.db.refresh(state)
        return state

    def _summary(self, previous: str | None, subject: str | None, body: str) -> str:
        snippet = f"{subject or 'No subject'}: {' '.join(body.split())[:120]}"
        if not previous:
            return snippet
        return f"{previous}\n{snippet}"[-1000:]
