from sqlalchemy.orm import Session

from backend.app.models import NoResponseTask
from backend.app.services.no_response_service import NoResponseService


class NoResponseWorkflow:
    def __init__(self, db: Session):
        self.db = db

    def process_due(self) -> list[dict]:
        tasks = self.db.query(NoResponseTask).filter(NoResponseTask.status == "due").all()
        return [NoResponseService(self.db).process_task(task) for task in tasks]
