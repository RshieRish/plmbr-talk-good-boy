from sqlalchemy.orm import Session

from backend.app.models import Contact, Message


class CompanyContextService:
    def __init__(self, db: Session):
        self.db = db

    def summarize(self, contact: Contact) -> dict:
        domain = contact.primary_email.split("@")[-1]
        related = (
            self.db.query(Message)
            .filter(Message.sender_email.like(f"%@{domain}"))
            .order_by(Message.created_at.desc())
            .limit(5)
            .all()
        )
        return {
            "company_name": contact.company_name,
            "domain": domain,
            "recent_message_count": len(related),
            "recent_subjects": [message.subject for message in related if message.subject],
        }
