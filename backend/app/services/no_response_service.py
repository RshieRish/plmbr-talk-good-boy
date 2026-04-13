from sqlalchemy.orm import Session

from backend.app.models import Contact, NoResponseTask, Thread
from backend.app.services.investor_policy_service import InvestorPolicyService
from backend.app.services.sales_policy_service import SalesPolicyService


class NoResponseService:
    def __init__(self, db: Session):
        self.db = db

    def process_task(self, task: NoResponseTask) -> dict:
        contact = self.db.get(Contact, task.contact_id)
        thread = self.db.get(Thread, task.thread_id)
        if contact is None or thread is None:
            task.status = "skipped"
            self.db.add(task)
            self.db.commit()
            return {"status": "skipped", "track": task.role_track}
        if task.role_track == "investor":
            result = InvestorPolicyService(self.db).send_followup(contact, thread, reason="no_response")
        else:
            result = SalesPolicyService(self.db).send_followup(contact, thread, reason="no_response")
        task.status = "completed" if result["status"] in {"sent", "intro_ask_sent", "intro_ask_already_sent"} else result["status"]
        self.db.add(task)
        self.db.commit()
        result["track"] = task.role_track
        return result
