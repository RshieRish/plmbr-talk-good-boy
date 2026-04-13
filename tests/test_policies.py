from sqlalchemy.orm import Session

from backend.app.models import Contact, ContactState, Message, NoResponseTask, Thread
from backend.app.services.investor_policy_service import InvestorPolicyService
from backend.app.services.no_response_service import NoResponseService
from backend.app.services.sales_policy_service import SalesPolicyService


def make_contact_thread(
    db: Session,
    *,
    email: str = "emily@northstar.vc",
    name: str = "Emily Chen",
    role_track: str = "investor",
) -> tuple[Contact, Thread, ContactState]:
    contact = Contact(
        full_name=name,
        company_name="Northstar",
        primary_email=email,
        contact_type=role_track,
        source="test",
    )
    db.add(contact)
    db.flush()
    thread = Thread(
        contact_id=contact.id,
        role_track=role_track,
        channel_type="email",
        provider_source="inkbox",
        external_thread_id=f"thread-{email}",
        subject="Inkbox follow-up",
        status="active",
    )
    db.add(thread)
    db.flush()
    state = ContactState(
        contact_id=contact.id,
        cluster_id=thread.cluster_id,
        role_track=role_track,
        current_stage="open",
        current_intent="unknown",
    )
    db.add(state)
    db.commit()
    return contact, thread, state


def test_investor_followup_always_ccs_founder_and_searches_history(db_session: Session) -> None:
    contact, thread, _state = make_contact_thread(db_session)

    result = InvestorPolicyService(db_session).send_followup(contact, thread, reason="no_response")

    assert result["status"] == "sent"
    message = db_session.query(Message).filter_by(direction="outbound").one()
    assert "founder@inkbox.local" in message.cc_json
    assert db_session.query(Message).filter_by(direction="outbound").count() == 1
    action_types = [log.action_type for log in result["logs"]]
    assert "history_search" in action_types
    assert "investor_followup_sent" in action_types


def test_investor_hard_pass_suppresses_followups_and_sends_intro_ask_once(
    db_session: Session,
) -> None:
    contact, thread, state = make_contact_thread(db_session)
    state.hard_pass = True
    db_session.commit()

    first = InvestorPolicyService(db_session).handle_hard_pass(contact, thread, state)
    second = InvestorPolicyService(db_session).handle_hard_pass(contact, thread, state)

    assert first["status"] == "intro_ask_sent"
    assert second["status"] == "intro_ask_already_sent"
    assert state.intro_ask_sent is True
    outbound = db_session.query(Message).filter_by(direction="outbound").all()
    assert len(outbound) == 1
    assert "intro" in outbound[0].body_text.lower()
    action_types = [
        row.action_type
        for row in db_session.execute(
            db_session.query(type(first["logs"][0])).statement
        ).scalars()
    ]
    assert "standard_followup_suppressed" in action_types
    assert "intro_ask_sent" in action_types
    assert "intro_ask_skipped" in action_types


def test_no_response_service_uses_investor_and_sales_tracks(db_session: Session) -> None:
    investor, investor_thread, _ = make_contact_thread(db_session)
    sales, sales_thread, _ = make_contact_thread(
        db_session,
        email="sam@clinic.example",
        name="Sam Provider",
        role_track="sales",
    )
    investor_task = NoResponseTask(
        contact_id=investor.id,
        thread_id=investor_thread.id,
        role_track="investor",
        task_type="no_response",
        status="due",
    )
    sales_task = NoResponseTask(
        contact_id=sales.id,
        thread_id=sales_thread.id,
        role_track="sales",
        task_type="no_response",
        status="due",
    )
    db_session.add_all([investor_task, sales_task])
    db_session.commit()

    investor_result = NoResponseService(db_session).process_task(investor_task)
    sales_result = NoResponseService(db_session).process_task(sales_task)

    assert investor_result["track"] == "investor"
    assert investor_result["status"] == "sent"
    assert sales_result["track"] == "sales"
    assert sales_result["status"] in {"sent", "call_scheduled"}
    sales_message = (
        db_session.query(Message)
        .filter(Message.thread_id == sales_thread.id, Message.direction == "outbound")
        .one()
    )
    assert "founder@inkbox.local" not in sales_message.cc_json


def test_sales_policy_can_follow_up_without_founder_cc(db_session: Session) -> None:
    contact, thread, _state = make_contact_thread(
        db_session,
        email="lee@provider.example",
        name="Lee Provider",
        role_track="sales",
    )

    result = SalesPolicyService(db_session).send_followup(contact, thread, reason="no_response")

    assert result["status"] == "sent"
    message = db_session.query(Message).filter_by(thread_id=thread.id, direction="outbound").one()
    assert message.cc_json == []
