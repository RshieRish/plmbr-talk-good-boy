from sqlalchemy.orm import Session

from backend.app.services.telegram_command_service import TelegramCommandService


class FounderCommandWorkflow:
    def __init__(self, db: Session):
        self.db = db

    def process(self, text: str) -> dict:
        return TelegramCommandService(self.db).execute(text)
