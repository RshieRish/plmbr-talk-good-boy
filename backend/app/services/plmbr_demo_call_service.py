from typing import Any
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.models import Contact, ContactState, Thread
from backend.app.services.action_log_service import ActionLogService
from backend.app.services.plmbr_replication_service import PLMBR_CLAIM_BASE_URL, PlmbrProviderRow, PlmbrReplicationService
from backend.app.services.telegram_service import TelegramService
from backend.app.tools.action_tools import ActionTools


DEFAULT_DEMO_PROVIDER_EMAIL = "rishabnandi@gmail.com"
DEFAULT_DEMO_PROVIDER_PHONE = "9788720080"
DEFAULT_DEMO_PROVIDER_NAME = "Rishab Nandi"
DEFAULT_DEMO_PROVIDER_COMPANY = "Rishab Nandi Plumbing"


class PlmbrDemoCallService:
    def __init__(
        self,
        db: Session,
        *,
        action_tools: ActionTools | None = None,
        telegram_service: Any | None = None,
    ):
        self.db = db
        self.settings = get_settings()
        self.action_tools = action_tools
        self.telegram_service = telegram_service

    def run(
        self,
        *,
        provider_email: str = DEFAULT_DEMO_PROVIDER_EMAIL,
        provider_phone: str = DEFAULT_DEMO_PROVIDER_PHONE,
        provider_uuid: str | None = None,
        business_name: str = DEFAULT_DEMO_PROVIDER_COMPANY,
        client_websocket_url: str | None = None,
    ) -> dict:
        provider_email = provider_email or DEFAULT_DEMO_PROVIDER_EMAIL
        provider_phone = _phone_or_default(provider_phone)
        provider_uuid = provider_uuid or _provider_uuid(provider_email)
        claim_link = _claim_link(provider_uuid)
        contact, thread, state = self._upsert_unclaimed_provider(
            provider_uuid=provider_uuid,
            business_name=business_name,
            provider_email=provider_email,
            provider_phone=provider_phone,
        )
        tools = self.action_tools or ActionTools(
            self.db,
            inkbox_call_websocket_url=_plmbr_script_url(client_websocket_url or self.settings.inkbox_call_websocket_url),
        )

        call, call_log = tools.place_call(contact, thread, reason="real_plmbr_demo_claim")
        if not call_log.action_payload_json.get("inkbox_live_placed"):
            block_log = ActionLogService(self.db).log(
                "plmbr_demo_claim_email_blocked",
                contact_id=contact.id,
                cluster_id=thread.cluster_id,
                thread_id=thread.id,
                payload={
                    "reason": "call_not_accepted",
                    "call_id": call.id,
                    "external_call_id": call.external_call_id,
                    "provider_phone": provider_phone,
                    "provider_email": provider_email,
                    "claim_link": claim_link,
                },
                status="blocked",
            )
            telegram_log = self._send_telegram(
                f"Real PLMBR provider flow: Inkbox did not accept the call to {provider_phone}, "
                f"so I did not send the claim email to {provider_email}.",
            )
            return {
                "status": "call_not_accepted",
                "contact_id": contact.id,
                "thread_id": thread.id,
                "call_id": call.id,
                "call_log_id": call_log.id,
                "block_log_id": block_log.id,
                "telegram_log_id": getattr(telegram_log, "id", None),
                "claim_link": claim_link,
                "email_sent": False,
                "call": call_log.action_payload_json,
            }

        body = _claim_email_body(contact, claim_link)
        message, email_log = tools.send_email(
            contact,
            thread,
            subject="Claim your PLMBR provider account",
            body=body,
            role_track="sales",
            cc=[],
            action_type="plmbr_demo_claim_email_sent",
        )
        email_sent = bool(email_log.action_payload_json.get("inkbox_live_sent"))
        final_status = "claim_email_sent" if email_sent else "claim_email_not_accepted"
        flow_log = ActionLogService(self.db).log(
            "plmbr_demo_provider_flow_completed",
            contact_id=contact.id,
            cluster_id=thread.cluster_id,
            thread_id=thread.id,
            payload={
                "provider_email": provider_email,
                "provider_phone": provider_phone,
                "provider_uuid": provider_uuid,
                "claim_link": claim_link,
                "call_id": call.id,
                "call_log_id": call_log.id,
                "message_id": message.id,
                "email_log_id": email_log.id,
                "email_sent": email_sent,
            },
            status="ok" if email_sent else "provider_error",
        )
        telegram_log = self._send_telegram(
            f"Real PLMBR provider flow: call accepted for {provider_phone}; claim email "
            f"{'sent' if email_sent else 'was not accepted'} to {provider_email}. Claim link: {claim_link}",
        )
        return {
            "status": final_status,
            "contact_id": contact.id,
            "thread_id": thread.id,
            "call_id": call.id,
            "call_log_id": call_log.id,
            "message_id": message.id,
            "email_log_id": email_log.id,
            "flow_log_id": flow_log.id,
            "telegram_log_id": getattr(telegram_log, "id", None),
            "claim_link": claim_link,
            "email_sent": email_sent,
            "call": call_log.action_payload_json,
            "email": email_log.action_payload_json,
        }

    def _upsert_unclaimed_provider(
        self,
        *,
        provider_uuid: str,
        business_name: str,
        provider_email: str,
        provider_phone: str,
    ) -> tuple[Contact, Thread, ContactState]:
        result = PlmbrReplicationService(self.db).replicate_rows(
            [
                PlmbrProviderRow(
                    provider_uuid=provider_uuid,
                    business_name=business_name,
                    email=provider_email,
                    phone=provider_phone,
                    claimed_account=False,
                    outreach_job_id="real-demo-call",
                    outreach_state="demo_call_requested",
                    job_summary="Founder-triggered real PLMBR provider claim flow.",
                )
            ]
        )
        contact = self.db.get(Contact, result["contact_ids"][0])
        thread = (
            self.db.query(Thread)
            .filter(Thread.contact_id == contact.id, Thread.external_thread_id == f"plmbr-provider-{provider_uuid}")
            .one()
        )
        state = (
            self.db.query(ContactState)
            .filter(ContactState.contact_id == contact.id, ContactState.role_track == "sales")
            .order_by(ContactState.updated_at.desc())
            .first()
        )
        return contact, thread, state

    def _send_telegram(self, text: str) -> object:
        service = self.telegram_service or TelegramService(self.db)
        return service.send_confirmation(text, live=True)


def _provider_uuid(provider_email: str) -> str:
    return str(uuid5(NAMESPACE_URL, f"plmbr-demo-provider:{provider_email.lower()}"))


def _claim_link(provider_uuid: str) -> str:
    return f"{PLMBR_CLAIM_BASE_URL}?claim={provider_uuid}"


def _phone_or_default(value: str | None) -> str:
    text = str(value or "").strip()
    digits = "".join(ch for ch in text if ch.isdigit())
    if len(digits) in {10, 11}:
        return text
    return DEFAULT_DEMO_PROVIDER_PHONE


def _plmbr_script_url(value: str | None) -> str | None:
    if not value:
        return None
    if "script=" in value:
        return value
    separator = "&" if "?" in value else "?"
    return f"{value}{separator}script=plmbr_claim"


def _claim_email_body(contact: Contact, claim_link: str) -> str:
    first_name = (contact.full_name or DEFAULT_DEMO_PROVIDER_NAME).split()[0]
    company = contact.company_name or contact.full_name or DEFAULT_DEMO_PROVIDER_COMPANY
    return (
        f"Hi {first_name}, PLMBR has an unclaimed provider account for {company}. "
        f"I just placed a quick verification call so we can make sure the account goes to the right person. "
        f"You can claim it here: {claim_link}"
    )
