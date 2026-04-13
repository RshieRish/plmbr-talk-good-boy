from sqlalchemy.orm import Session

from backend.app.models import Contact, PendingQuestion, Thread


class FounderSummaryService:
    def __init__(self, db: Session):
        self.db = db

    def update_me(self) -> str:
        contacts = self.db.query(Contact).count()
        threads = self.db.query(Thread).count()
        pending = self.db.query(PendingQuestion).filter(PendingQuestion.status == "open").count()
        return f"{contacts} contacts, {threads} threads, {pending} open founder questions."

    def needs_attention(self) -> str:
        pending = self.db.query(PendingQuestion).filter(PendingQuestion.status == "open").all()
        if not pending:
            return "Nothing is blocked on you right now."
        return "; ".join(question.question_text for question in pending)

    def status_on(self, contact: Contact) -> str:
        thread = self.db.query(Thread).filter(Thread.contact_id == contact.id).order_by(Thread.updated_at.desc()).first()
        if thread is None:
            return f"{contact.full_name} has a contact record but no active thread yet."
        return f"{contact.full_name}: {thread.status} {thread.role_track} thread, mode {thread.automation_mode}."
