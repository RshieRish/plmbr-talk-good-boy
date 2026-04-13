from sqlalchemy.orm import Session

from backend.app.models import Contact, Thread
from backend.app.services.gmail_import_service import GmailImportService
from backend.app.services.telegram_service import TelegramService


def test_gmail_import_service_exposes_real_history_backfill(db_session: Session) -> None:
    service = GmailImportService(db_session)

    assert hasattr(service, "import_real_history")
    assert hasattr(service, "send_real_email")


def test_telegram_service_exposes_real_send(db_session: Session) -> None:
    service = TelegramService(db_session)

    assert hasattr(service, "send_live_message")


def test_telegram_confirmation_logs_provider_result(db_session: Session) -> None:
    service = TelegramService(db_session)

    result = service.send_confirmation("Inkbox live provider surface test", live=False)

    assert result.action_payload_json["provider"] == "telegram"
    assert result.action_payload_json["live_requested"] is False


def test_gmail_import_service_can_import_real_shaped_message(db_session: Session) -> None:
    service = GmailImportService(db_session)

    result = service.import_messages_from_gmail_api(
        [
            {
                "id": "real-shape-1",
                "payload": {
                    "headers": [
                        {"name": "From", "value": "Actual Sender <actual.sender@example.com>"},
                        {"name": "Subject", "value": "Actual Gmail shape"},
                        {"name": "Date", "value": "Mon, 13 Apr 2026 12:00:00 -0400"},
                    ],
                    "body": {"data": "QWN0dWFsIGJvZHkgZnJvbSBHbWFpbCBzaGFwZS4="},
                },
                "labelIds": ["INBOX"],
                "snippet": "Actual body from Gmail shape.",
            }
        ]
    )

    contact = db_session.query(Contact).one()
    thread = db_session.query(Thread).one()
    assert result["imported_messages"] == 1
    assert contact.primary_email == "actual.sender@example.com"
    assert thread.provider_source == "gmail"
