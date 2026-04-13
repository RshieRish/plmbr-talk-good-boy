from sqlalchemy.orm import Session

from backend.app.models import Contact, ContactAlias, ContactState, Message, Thread
from backend.app.services.action_log_service import ActionLogService


class EmailHistorySearchService:
    def __init__(self, db: Session):
        self.db = db

    def search_before_send(
        self,
        contact: Contact,
        thread: Thread,
        *,
        action: str,
    ) -> dict:
        aliases = [
            alias.email
            for alias in self.db.query(ContactAlias).filter(ContactAlias.contact_id == contact.id).all()
        ]
        messages = (
            self.db.query(Message)
            .filter((Message.thread_id == thread.id) | (Message.cluster_id == thread.cluster_id))
            .order_by(Message.created_at.desc())
            .limit(10)
            .all()
        )
        state = (
            self.db.query(ContactState)
            .filter(ContactState.contact_id == contact.id)
            .order_by(ContactState.updated_at.desc())
            .first()
        )
        context = {
            "contact_id": contact.id,
            "thread_id": thread.id,
            "action": action,
            "aliases": aliases,
            "recent_subjects": [message.subject for message in messages if message.subject],
            "message_count": len(messages),
            "company_name": contact.company_name,
            "hard_pass": bool(state and state.hard_pass),
            "soft_pass": bool(state and state.soft_pass),
            "intro_ask_sent": bool(state and state.intro_ask_sent),
            "prior_deck": any("deck" in (message.subject or "").lower() or "deck" in message.body_text.lower() for message in messages),
            "prior_calls": 0,
            "founder_answers": [],
        }
        log = ActionLogService(self.db).log(
            "history_search",
            contact_id=contact.id,
            cluster_id=thread.cluster_id,
            thread_id=thread.id,
            payload=context,
        )
        return {"context": context, "log": log}
