import httpx
from sqlalchemy.orm import Session

from backend.app.models import AgentIdentity, Contact, Message, Thread
from backend.app.services.inkbox_service import InkboxService
from backend.app.tools.action_tools import ActionTools


class RecordingHttpClient:
    def __init__(self, responses: list[dict]):
        self.responses = list(responses)
        self.requests: list[dict] = []

    def request(self, method: str, url: str, **kwargs):
        self.requests.append({"method": method, "url": url, **kwargs})
        body = self.responses.pop(0) if self.responses else {}
        return httpx.Response(201, json=body, request=httpx.Request(method, url))


class RecordingInkboxService:
    def __init__(self):
        self.sent_emails: list[dict] = []
        self.placed_calls: list[dict] = []

    def send_email(self, mailbox_email: str, *, to, subject: str, body_text: str, cc=None, bcc=None, body_html=None):
        payload = {
            "mailbox_email": mailbox_email,
            "to": list(to),
            "cc": list(cc or []),
            "bcc": list(bcc or []),
            "subject": subject,
            "body_text": body_text,
            "body_html": body_html,
        }
        self.sent_emails.append(payload)
        return {
            "id": "inkbox-message-1",
            "message_id": "<inkbox-message-1@example.test>",
            "thread_id": "inkbox-thread-1",
            "status": "queued",
        }

    def place_call(self, *, from_number: str, to_number: str, client_websocket_url: str | None = None):
        payload = {
            "from_number": from_number,
            "to_number": to_number,
            "client_websocket_url": client_websocket_url,
        }
        self.placed_calls.append(payload)
        return {"id": "inkbox-call-1", "status": "initiated"}


def _sales_contact_thread(db: Session) -> tuple[Contact, Thread]:
    contact = Contact(
        full_name="Rish Test",
        primary_email="rish@example.com",
        phone="9788720080",
        contact_type="sales",
        source="test",
    )
    db.add(contact)
    db.flush()
    thread = Thread(
        contact_id=contact.id,
        role_track="sales",
        channel_type="email",
        provider_source="inkbox",
        subject="PLMBR claim",
        status="active",
    )
    db.add(thread)
    db.commit()
    return contact, thread


def test_inkbox_service_builds_identity_mail_and_call_requests() -> None:
    http = RecordingHttpClient(
        [
            {"agent_handle": "inkbox-sales", "email_address": "inkbox-sales@inkboxmail.com"},
            {"agent_handle": "inkbox-sales", "phone_number": {"id": "phone-1"}},
            {"id": "message-1", "status": "queued"},
            {"id": "call-1", "status": "initiated"},
        ]
    )
    service = InkboxService(
        api_key="test-key",
        http_client=http,
        identity_base_url="https://example.test/api/v1/identities",
        mail_base_url="https://example.test/api/v1/mail",
        phone_base_url="https://example.test/api/v1/phone",
    )

    service.create_identity(
        "inkbox-sales",
        mailbox={"display_name": "Inkbox Sales", "email_local_part": "inkbox-sales"},
        phone_number={"type": "toll_free", "incoming_call_action": "auto_reject"},
    )
    service.assign_phone_number("inkbox-sales", "phone-1")
    service.send_email(
        "inkbox-sales@inkboxmail.com",
        to=["rish@example.com"],
        cc=["founder@example.com"],
        subject="PLMBR claim",
        body_text="Claim your account.",
    )
    service.place_call(from_number="+15551234567", to_number="9788720080", client_websocket_url="wss://agent.example/ws")

    assert http.requests[0]["method"] == "POST"
    assert http.requests[0]["url"] == "https://example.test/api/v1/identities"
    assert http.requests[0]["json"] == {
        "agent_handle": "inkbox-sales",
        "mailbox": {"display_name": "Inkbox Sales", "email_local_part": "inkbox-sales"},
        "phone_number": {"type": "toll_free", "incoming_call_action": "auto_reject"},
    }
    assert http.requests[0]["headers"]["X-API-Key"] == "test-key"
    assert http.requests[1]["url"] == "https://example.test/api/v1/identities/inkbox-sales/phone_number"
    assert http.requests[1]["json"] == {"phone_number_id": "phone-1"}
    assert http.requests[2]["url"] == "https://example.test/api/v1/mail/mailboxes/inkbox-sales%40inkboxmail.com/messages"
    assert http.requests[2]["json"]["recipients"] == {
        "to": ["rish@example.com"],
        "cc": ["founder@example.com"],
        "bcc": [],
    }
    assert http.requests[3]["url"] == "https://example.test/api/v1/phone/place-call"
    assert http.requests[3]["json"] == {
        "from_number": "+15551234567",
        "to_number": "+19788720080",
        "client_websocket_url": "wss://agent.example/ws",
    }


def test_action_tools_sends_email_through_live_inkbox_identity(db_session: Session) -> None:
    contact, thread = _sales_contact_thread(db_session)
    db_session.add(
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
    db_session.commit()
    service = RecordingInkboxService()

    message, log = ActionTools(db_session, inkbox_service=service, live_inkbox=True).send_email(
        contact,
        thread,
        subject="PLMBR claim",
        body="Claim your account.",
        role_track="sales",
        cc=["founder@example.com"],
    )

    assert service.sent_emails == [
        {
            "mailbox_email": "inkbox-sales@inkboxmail.com",
            "to": ["rish@example.com"],
            "cc": ["founder@example.com"],
            "bcc": [],
            "subject": "PLMBR claim",
            "body_text": "Claim your account.",
            "body_html": None,
        }
    ]
    assert message.external_message_id == "inkbox-message-1"
    assert message.sender_email == "inkbox-sales@inkboxmail.com"
    assert log.action_payload_json["inkbox_live_sent"] is True


def test_action_tools_keeps_placeholder_cc_local_but_filters_it_from_live_inkbox(db_session: Session) -> None:
    contact, thread = _sales_contact_thread(db_session)
    db_session.add(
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
    db_session.commit()
    service = RecordingInkboxService()

    message, log = ActionTools(db_session, inkbox_service=service, live_inkbox=True).send_email(
        contact,
        thread,
        subject="PLMBR claim",
        body="Claim your account.",
        role_track="sales",
        cc=["founder@inkbox.local"],
    )

    assert service.sent_emails[0]["cc"] == []
    assert message.cc_json == ["founder@inkbox.local"]
    assert log.action_payload_json["cc"] == ["founder@inkbox.local"]
    assert log.action_payload_json["provider_cc"] == []
    assert log.action_payload_json["inkbox_live_sent"] is True


def test_action_tools_places_call_through_live_inkbox_identity(db_session: Session) -> None:
    contact, thread = _sales_contact_thread(db_session)
    db_session.add(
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
    db_session.commit()
    service = RecordingInkboxService()

    call, log = ActionTools(
        db_session,
        inkbox_service=service,
        live_inkbox=True,
        inkbox_call_websocket_url="wss://agent.example/ws",
    ).place_call(contact, thread, reason="claim_account")

    assert service.placed_calls == [
        {
            "from_number": "+15551234567",
            "to_number": "9788720080",
            "client_websocket_url": "wss://agent.example/ws",
        }
    ]
    assert call.external_call_id == "inkbox-call-1"
    assert call.outcome == "initiated"
    assert log.action_payload_json["inkbox_live_placed"] is True
