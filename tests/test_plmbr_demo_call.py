from sqlalchemy.orm import Session

from backend.app.models import AgentIdentity, CallLog, Message
from backend.app.services.plmbr_demo_call_service import PlmbrDemoCallService
from backend.app.tools.action_tools import ActionTools


class OrderedInkboxService:
    def __init__(self, *, fail_call: bool = False):
        self.fail_call = fail_call
        self.events: list[str] = []

    def place_call(self, *, from_number: str, to_number: str, client_websocket_url: str | None = None):
        self.events.append("call")
        if self.fail_call:
            raise RuntimeError("call rejected")
        return {"id": "inkbox-call-demo-1", "status": "initiated"}

    def send_email(self, mailbox_email: str, *, to, subject: str, body_text: str, cc=None, bcc=None, body_html=None):
        self.events.append("email")
        return {
            "id": "inkbox-email-demo-1",
            "message_id": "<inkbox-email-demo-1@example.test>",
            "thread_id": "inkbox-thread-demo-1",
            "status": "sent",
        }


class RecordingTelegramService:
    def __init__(self):
        self.messages: list[dict] = []

    def send_confirmation(self, text: str, *, live: bool = False):
        self.messages.append({"text": text, "live": live})
        return type(
            "TelegramLog",
            (),
            {"id": 900, "action_payload_json": {"live_sent": live, "text": text}, "result_status": "ok"},
        )()


def _add_sales_identity(db: Session) -> None:
    db.add(
        AgentIdentity(
            name="Inkbox Sales Operator",
            inkbox_identity_id="inkbox-sales-live",
            mailbox_id="mailbox-live",
            phone_number_id="phone-live",
            email_address="inkbox-sales@inkboxmail.com",
            phone_number="+15551234567",
            role="sales",
            active=True,
        )
    )
    db.commit()


def test_real_plmbr_demo_call_places_call_before_claim_email_and_telegram(db_session: Session) -> None:
    _add_sales_identity(db_session)
    inkbox = OrderedInkboxService()
    telegram = RecordingTelegramService()
    tools = ActionTools(
        db_session,
        inkbox_service=inkbox,
        live_inkbox=True,
        inkbox_call_websocket_url="wss://agent.example/ws/inkbox/call-agent?script=plmbr_claim",
    )

    result = PlmbrDemoCallService(db_session, action_tools=tools, telegram_service=telegram).run(
        provider_email="rishabnandi@gmail.com",
        provider_phone="9788720080",
        provider_uuid="provider-demo-rishab-1",
    )

    assert result["status"] == "claim_email_sent"
    assert inkbox.events == ["call", "email"]
    assert result["claim_link"].endswith("/provider/signup?claim=provider-demo-rishab-1")
    call = db_session.query(CallLog).one()
    message = db_session.query(Message).filter_by(direction="outbound").one()
    assert call.external_call_id == "inkbox-call-demo-1"
    assert message.external_message_id == "inkbox-email-demo-1"
    assert message.sender_email == "inkbox-sales@inkboxmail.com"
    assert message.recipient_json == ["rishabnandi@gmail.com"]
    assert "provider-demo-rishab-1" in message.body_text
    assert telegram.messages and telegram.messages[0]["live"] is True
    assert "rishabnandi@gmail.com" in telegram.messages[0]["text"]


def test_real_plmbr_demo_call_does_not_email_if_call_is_not_accepted(db_session: Session) -> None:
    _add_sales_identity(db_session)
    inkbox = OrderedInkboxService(fail_call=True)
    telegram = RecordingTelegramService()
    tools = ActionTools(db_session, inkbox_service=inkbox, live_inkbox=True)

    result = PlmbrDemoCallService(db_session, action_tools=tools, telegram_service=telegram).run(
        provider_email="rishabnandi@gmail.com",
        provider_phone="9788720080",
        provider_uuid="provider-demo-rishab-2",
    )

    assert result["status"] == "call_not_accepted"
    assert inkbox.events == ["call"]
    assert db_session.query(Message).filter_by(direction="outbound").count() == 0
    assert telegram.messages and "did not send" in telegram.messages[0]["text"]
