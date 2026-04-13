from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.models import Contact, ContactState, Thread
from backend.app.services.action_log_service import ActionLogService
from backend.app.services.email_history_search_service import EmailHistorySearchService
from backend.app.tools.action_tools import ActionTools


class SalesPolicyService:
    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()

    def send_followup(self, contact: Contact, thread: Thread, *, reason: str) -> dict:
        state = self._state_for(contact, thread)
        if state and state.nurture_status == "plmbr_unclaimed":
            return self.send_claim_request(contact, thread, state, reason=reason)
        blocked = self._autonomous_block_reason()
        if blocked:
            log = ActionLogService(self.db).log(
                "sales_followup_blocked",
                contact_id=contact.id,
                cluster_id=thread.cluster_id,
                thread_id=thread.id,
                payload={"reason": blocked},
                status="blocked",
            )
            return {"status": "blocked", "track": "sales", "logs": [log]}
        search = EmailHistorySearchService(self.db).search_before_send(contact, thread, action="sales_followup")
        body = (
            f"Hi {contact.full_name.split()[0]}, checking back on Inkbox for your team. "
            "I can send a calendar link or queue a quick call if that is easier."
        )
        _message, send_log = ActionTools(self.db).send_email(
            contact,
            thread,
            subject="Inkbox follow-up",
            body=body,
            role_track="sales",
            cc=[],
            action_type="sales_email_sent",
        )
        policy_log = ActionLogService(self.db).log(
            "sales_followup_sent",
            contact_id=contact.id,
            cluster_id=thread.cluster_id,
            thread_id=thread.id,
            payload={"reason": reason, "cadence": "direct"},
        )
        return {"status": "sent", "track": "sales", "logs": [search["log"], send_log, policy_log]}

    def send_claim_request(self, contact: Contact, thread: Thread, state: ContactState, *, reason: str) -> dict:
        blocked = self._autonomous_block_reason()
        if blocked:
            log = ActionLogService(self.db).log(
                "sales_claim_request_blocked",
                contact_id=contact.id,
                cluster_id=thread.cluster_id,
                thread_id=thread.id,
                payload={"reason": blocked},
                status="blocked",
            )
            return {"status": "blocked", "track": "sales", "logs": [log]}
        search = EmailHistorySearchService(self.db).search_before_send(contact, thread, action="sales_claim_request")
        claim_link = state.next_recommended_action or "https://www.plmbr.app/provider/signup"
        company = contact.company_name or contact.full_name
        body = (
            f"Hi {contact.full_name.split()[0]}, PLMBR has an unclaimed provider account for {company}. "
            f"You can claim it here: {claim_link}. "
            "I am also going to try a quick call so we can make sure the account goes to the right person."
        )
        _message, send_log = ActionTools(self.db).send_email(
            contact,
            thread,
            subject="Claim your PLMBR provider account",
            body=body,
            role_track="sales",
            cc=[],
            action_type="sales_claim_email_sent",
        )
        logs = [search["log"], send_log]
        call_log = None
        if contact.phone:
            _call, call_log = ActionTools(self.db).place_call(contact, thread, reason="claim_account")
            logs.append(call_log)
        policy_log = ActionLogService(self.db).log(
            "sales_claim_request_sent",
            contact_id=contact.id,
            cluster_id=thread.cluster_id,
            thread_id=thread.id,
            payload={"reason": reason, "claim_link": claim_link, "call_queued": call_log is not None},
        )
        logs.append(policy_log)
        return {"status": "claim_request_sent", "track": "sales", "logs": logs}

    def send_custom_email(self, contact: Contact, thread: Thread, *, subject: str, body: str, action_type: str) -> dict:
        search = EmailHistorySearchService(self.db).search_before_send(contact, thread, action=action_type)
        _message, send_log = ActionTools(self.db).send_email(
            contact,
            thread,
            subject=subject,
            body=body,
            role_track="sales",
            cc=[],
            action_type=action_type,
        )
        return {"status": "sent", "track": "sales", "logs": [search["log"], send_log]}

    def _autonomous_block_reason(self) -> str | None:
        if self.settings.emergency_stop_enabled:
            return "emergency_stop"
        if self.settings.quiet_hours_enabled:
            return "quiet_hours"
        return None

    def _state_for(self, contact: Contact, thread: Thread) -> ContactState | None:
        return (
            self.db.query(ContactState)
            .filter(ContactState.contact_id == contact.id, ContactState.role_track == thread.role_track)
            .order_by(ContactState.updated_at.desc())
            .first()
        )
