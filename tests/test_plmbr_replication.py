from sqlalchemy.orm import Session

from backend.app.models import CallLog, Contact, ContactState, Message, Thread
from backend.app.services.plmbr_replication_service import PlmbrProviderRow, PlmbrReplicationService
from backend.app.services.sales_policy_service import SalesPolicyService


def test_plmbr_replication_maps_unclaimed_provider_to_sales_claim_flow(db_session: Session) -> None:
    result = PlmbrReplicationService(db_session).replicate_rows(
        [
            PlmbrProviderRow(
                provider_uuid="provider-uuid-1",
                business_name="Atlas Plumbing",
                email="owner@atlas.example",
                phone="+15551234567",
                claimed_account=False,
                outreach_job_id="outreach-1",
                outreach_state="waiting_retry",
                job_summary="Kitchen sink repair in Boston.",
            )
        ]
    )

    assert result["imported"] == 1
    contact = db_session.query(Contact).filter_by(primary_email="owner@atlas.example").one()
    thread = db_session.query(Thread).filter_by(contact_id=contact.id).one()
    state = db_session.query(ContactState).filter_by(contact_id=contact.id).one()

    assert contact.source == "plmbr_replica"
    assert contact.contact_type == "sales"
    assert contact.company_name == "Atlas Plumbing"
    assert thread.role_track == "sales"
    assert thread.external_thread_id == "plmbr-provider-provider-uuid-1"
    assert "claim required" in thread.thread_summary.lower()
    assert state.nurture_status == "plmbr_unclaimed"
    assert state.current_intent == "claim_account"
    assert "/provider/signup?claim=provider-uuid-1" in state.next_recommended_action


def test_plmbr_replication_maps_claimed_provider_to_sales_update_flow(db_session: Session) -> None:
    PlmbrReplicationService(db_session).replicate_rows(
        [
            PlmbrProviderRow(
                provider_uuid="provider-uuid-2",
                business_name="Beacon Plumbing",
                email="team@beacon.example",
                phone="+15557654321",
                claimed_account=True,
                outreach_job_id="outreach-2",
                outreach_state="pending_wait_window",
                job_summary="Booked inspection follow-up.",
            )
        ]
    )

    contact = db_session.query(Contact).filter_by(primary_email="team@beacon.example").one()
    state = db_session.query(ContactState).filter_by(contact_id=contact.id).one()

    assert state.nurture_status == "plmbr_claimed"
    assert state.current_intent == "sales_update"
    assert state.next_recommended_action == "send_general_sales_update"


def test_sales_followup_for_unclaimed_plmbr_provider_sends_claim_email_and_call(db_session: Session) -> None:
    PlmbrReplicationService(db_session).replicate_rows(
        [
            PlmbrProviderRow(
                provider_uuid="provider-uuid-3",
                business_name="Claim Me Plumbing",
                email="owner@claim-me.example",
                phone="+15550001111",
                claimed_account=False,
                outreach_job_id="outreach-3",
                outreach_state="waiting_retry",
                job_summary="Emergency leak request.",
            )
        ]
    )
    contact = db_session.query(Contact).filter_by(primary_email="owner@claim-me.example").one()
    thread = db_session.query(Thread).filter_by(contact_id=contact.id).one()

    result = SalesPolicyService(db_session).send_followup(contact, thread, reason="manual_api")

    assert result["status"] == "claim_request_sent"
    message = db_session.query(Message).filter_by(thread_id=thread.id, direction="outbound").one()
    call = db_session.query(CallLog).filter_by(thread_id=thread.id).one()
    assert message.subject == "Claim your PLMBR provider account"
    assert "/provider/signup?claim=provider-uuid-3" in message.body_text
    assert call.summary == "Call queued for claim_account."
