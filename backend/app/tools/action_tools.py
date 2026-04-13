from datetime import UTC, datetime

from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.models import AgentIdentity, CallLog, Contact, Message, Thread
from backend.app.services.action_log_service import ActionLogService
from backend.app.services.inkbox_service import InkboxService


class ActionTools:
    def __init__(
        self,
        db: Session,
        *,
        inkbox_service: InkboxService | None = None,
        live_inkbox: bool | None = None,
        inkbox_call_websocket_url: str | None = None,
    ):
        self.db = db
        self.settings = get_settings()
        self.inkbox_service = inkbox_service or InkboxService()
        self.live_inkbox = bool(self.settings.inkbox_api_key) if live_inkbox is None else live_inkbox
        self.inkbox_call_websocket_url = inkbox_call_websocket_url or self.settings.inkbox_call_websocket_url

    def send_email(
        self,
        contact: Contact,
        thread: Thread,
        *,
        subject: str,
        body: str,
        role_track: str,
        cc: list[str] | None = None,
        action_type: str = "send_email",
    ) -> tuple[Message, object]:
        cc = cc or []
        identity = self._identity_for_role(role_track)
        live_result = None
        live_error = None
        sender_email = identity.email_address if identity else f"{role_track}@inkbox.local"
        provider_cc = [email for email in cc if self._is_real_mailbox(email)]
        if self.live_inkbox and identity and self._is_real_mailbox(identity.email_address):
            try:
                live_result = self.inkbox_service.send_email(
                    identity.email_address,
                    to=[contact.primary_email],
                    subject=subject,
                    body_text=body,
                    cc=provider_cc,
                )
            except Exception as exc:
                live_error = str(exc)
        message = Message(
            thread_id=thread.id,
            cluster_id=thread.cluster_id,
            channel="email",
            direction="outbound",
            provider_source="inkbox",
            external_message_id=(live_result or {}).get("id") or (live_result or {}).get("message_id"),
            subject=subject,
            body_text=body,
            sender_name="Inkbox Operator",
            sender_email=sender_email,
            recipient_json=[contact.primary_email],
            cc_json=cc,
            sent_at=datetime.now(UTC),
        )
        thread.last_outbound_at = message.sent_at
        thread.last_message_at = message.sent_at
        self.db.add_all([message, thread])
        self.db.commit()
        self.db.refresh(message)
        log = ActionLogService(self.db).log(
            action_type,
            contact_id=contact.id,
            cluster_id=thread.cluster_id,
            thread_id=thread.id,
            payload={
                "provider": "inkbox",
                "subject": subject,
                "to": contact.primary_email,
                "cc": cc,
                "provider_cc": provider_cc,
                "role_track": role_track,
                "mailbox": sender_email,
                "inkbox_live_requested": self.live_inkbox,
                "inkbox_live_sent": bool(live_result and not live_error),
                "inkbox_live_result": self._safe_provider_result(live_result or {}),
                "inkbox_live_error": live_error,
            },
            status="ok" if live_error is None else "provider_error",
        )
        return message, log

    def place_call(
        self,
        contact: Contact,
        thread: Thread,
        *,
        reason: str = "manual_command",
    ) -> tuple[CallLog, object]:
        identity = self._identity_for_role(thread.role_track)
        live_result = None
        live_error = None
        if self.live_inkbox and identity and identity.phone_number and contact.phone:
            try:
                live_result = self.inkbox_service.place_call(
                    from_number=identity.phone_number,
                    to_number=contact.phone,
                    client_websocket_url=self.inkbox_call_websocket_url,
                )
            except Exception as exc:
                live_error = str(exc)
        call = CallLog(
            contact_id=contact.id,
            cluster_id=thread.cluster_id,
            thread_id=thread.id,
            role_track=thread.role_track,
            external_call_id=(live_result or {}).get("id") or f"local-call-{int(datetime.now(UTC).timestamp())}",
            outcome=(live_result or {}).get("status") or ("provider_error" if live_error else "scheduled"),
            summary=f"Call queued for {reason}." if live_error is None else f"Inkbox call failed for {reason}: {live_error}",
            started_at=datetime.now(UTC),
        )
        self.db.add(call)
        self.db.commit()
        self.db.refresh(call)
        log = ActionLogService(self.db).log(
            "call_scheduled",
            contact_id=contact.id,
            cluster_id=thread.cluster_id,
            thread_id=thread.id,
            payload={
                "provider": "inkbox",
                "reason": reason,
                "phone": contact.phone,
                "from_number": identity.phone_number if identity else None,
                "role_track": thread.role_track,
                "inkbox_live_requested": self.live_inkbox,
                "inkbox_live_placed": bool(live_result and not live_error),
                "inkbox_live_result": self._safe_provider_result(live_result or {}),
                "inkbox_live_error": live_error,
            },
            status="ok" if live_error is None else "provider_error",
        )
        return call, log

    def send_telegram(
        self,
        text: str,
        *,
        action_type: str = "telegram_confirmation",
        live_requested: bool = False,
        live_result: dict | None = None,
    ) -> object:
        return ActionLogService(self.db).log(
            action_type,
            payload={
                "provider": "telegram",
                "chat_id": self.settings.telegram_chat_id,
                "text": text,
                "live_requested": live_requested,
                "live_sent": bool(live_result and live_result.get("ok")),
                "live_result": live_result or {},
            },
        )

    def _identity_for_role(self, role_track: str) -> AgentIdentity | None:
        identities = (
            self.db.query(AgentIdentity)
            .filter(AgentIdentity.role == role_track, AgentIdentity.active.is_(True))
            .order_by(AgentIdentity.updated_at.desc())
            .all()
        )
        if not identities:
            return None
        for identity in identities:
            if self._is_real_mailbox(identity.email_address) or identity.phone_number:
                return identity
        return identities[0]

    def _is_real_mailbox(self, email_address: str | None) -> bool:
        value = (email_address or "").strip().lower()
        return bool(value and "@" in value and not value.endswith(".local"))

    def _safe_provider_result(self, payload: dict) -> dict:
        allowed = {
            "id",
            "message_id",
            "thread_id",
            "status",
            "from_address",
            "to_addresses",
            "cc_addresses",
            "local_phone_number",
            "remote_phone_number",
            "direction",
            "created_at",
        }
        return {key: value for key, value in payload.items() if key in allowed}
