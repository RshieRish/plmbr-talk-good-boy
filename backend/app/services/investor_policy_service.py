from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.models import Contact, ContactState, Thread
from backend.app.services.action_log_service import ActionLogService
from backend.app.services.email_history_search_service import EmailHistorySearchService
from backend.app.services.founder_settings_service import founder_email_for_cc
from backend.app.services.intro_ask_policy_service import IntroAskPolicyService
from backend.app.tools.action_tools import ActionTools


class InvestorPolicyService:
    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()

    def send_followup(self, contact: Contact, thread: Thread, *, reason: str) -> dict:
        state = self._state_for(contact, thread)
        if state and state.hard_pass:
            return self.handle_hard_pass(contact, thread, state)
        blocked = self._autonomous_block_reason()
        if blocked:
            log = ActionLogService(self.db).log(
                "investor_followup_blocked",
                contact_id=contact.id,
                cluster_id=thread.cluster_id,
                thread_id=thread.id,
                payload={"reason": blocked},
                status="blocked",
            )
            return {"status": "blocked", "track": "investor", "logs": [log]}
        search = EmailHistorySearchService(self.db).search_before_send(contact, thread, action="investor_followup")
        body = (
            f"Hi {contact.full_name.split()[0]}, wanted to gently follow up on Inkbox. "
            "Happy to resend the deck or share updated metrics if helpful."
        )
        founder_email = founder_email_for_cc(self.db)
        _message, send_log = ActionTools(self.db).send_email(
            contact,
            thread,
            subject="Following up on Inkbox",
            body=body,
            role_track="investor",
            cc=[founder_email],
            action_type="investor_email_sent",
        )
        policy_log = ActionLogService(self.db).log(
            "investor_followup_sent",
            contact_id=contact.id,
            cluster_id=thread.cluster_id,
            thread_id=thread.id,
            payload={"reason": reason, "cadence": "light", "cc": [founder_email]},
        )
        return {"status": "sent", "track": "investor", "logs": [search["log"], send_log, policy_log]}

    def send_custom_email(self, contact: Contact, thread: Thread, *, subject: str, body: str, action_type: str) -> dict:
        search = EmailHistorySearchService(self.db).search_before_send(contact, thread, action=action_type)
        founder_email = founder_email_for_cc(self.db)
        _message, send_log = ActionTools(self.db).send_email(
            contact,
            thread,
            subject=subject,
            body=body,
            role_track="investor",
            cc=[founder_email],
            action_type=action_type,
        )
        return {"status": "sent", "track": "investor", "logs": [search["log"], send_log]}

    def handle_hard_pass(self, contact: Contact, thread: Thread, state: ContactState) -> dict:
        return IntroAskPolicyService(self.db).handle_hard_pass(contact, thread, state)

    def _state_for(self, contact: Contact, thread: Thread) -> ContactState | None:
        return (
            self.db.query(ContactState)
            .filter(ContactState.contact_id == contact.id, ContactState.role_track == thread.role_track)
            .order_by(ContactState.updated_at.desc())
            .first()
        )

    def _autonomous_block_reason(self) -> str | None:
        if self.settings.emergency_stop_enabled:
            return "emergency_stop"
        if self.settings.quiet_hours_enabled:
            return "quiet_hours"
        return None
