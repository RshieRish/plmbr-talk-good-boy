from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.models import Contact, ContactState, Thread
from backend.app.services.action_log_service import ActionLogService
from backend.app.services.founder_settings_service import founder_email_for_cc
from backend.app.tools.action_tools import ActionTools


class IntroAskPolicyService:
    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()

    def handle_hard_pass(self, contact: Contact, thread: Thread, state: ContactState) -> dict:
        logs = [
            ActionLogService(self.db).log(
                "standard_followup_suppressed",
                contact_id=contact.id,
                cluster_id=thread.cluster_id,
                thread_id=thread.id,
                payload={"reason": "investor_hard_pass"},
            )
        ]
        if state.intro_ask_sent:
            logs.append(
                ActionLogService(self.db).log(
                    "intro_ask_skipped",
                    contact_id=contact.id,
                    cluster_id=thread.cluster_id,
                    thread_id=thread.id,
                    payload={"reason": "intro_ask_already_sent"},
                )
            )
            return {"status": "intro_ask_already_sent", "track": "investor", "logs": logs}

        body = (
            f"Hi {contact.full_name.split()[0]}, thanks for taking a look. "
            "Totally understand the pass. If someone comes to mind who might be a better fit for Inkbox, "
            "I would be grateful for a quick intro."
        )
        founder_email = founder_email_for_cc(self.db)
        _message, send_log = ActionTools(self.db).send_email(
            contact,
            thread,
            subject="One last Inkbox ask",
            body=body,
            role_track="investor",
            cc=[founder_email],
            action_type="intro_ask_email_sent",
        )
        state.intro_ask_sent = True
        state.last_action = "intro_ask_sent"
        state.next_recommended_action = "do_not_follow_up"
        self.db.add(state)
        self.db.commit()
        logs.append(send_log)
        logs.append(
            ActionLogService(self.db).log(
                "intro_ask_sent",
                contact_id=contact.id,
                cluster_id=thread.cluster_id,
                thread_id=thread.id,
                payload={"cc": [founder_email]},
            )
        )
        return {"status": "intro_ask_sent", "track": "investor", "logs": logs}
