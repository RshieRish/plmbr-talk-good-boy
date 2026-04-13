from sqlalchemy.orm import Session

from backend.app.models import ActionLog, Contact, ContactAlias, ConversationCluster, Message, Thread, UserConfig
from backend.app.services.contact_resolution_service import ContactResolutionService
from backend.app.services.telegram_command_service import TelegramCommandService
from backend.app.workflows.gmail_backfill import GmailBackfillWorkflow
from backend.app.workflows.inbound_email import InboundEmailWorkflow


def test_gmail_backfill_builds_contacts_aliases_clusters_state_and_logs(
    db_session: Session,
) -> None:
    messages = [
        {
            "external_message_id": "gmail-1",
            "direction": "inbound",
            "sender_email": "emily@northstar.vc",
            "sender_name": "Emily Chen",
            "subject": "Re: Inkbox deck",
            "body_text": "Thanks for the deck. Let's meet next week.",
            "sent_at": "2026-04-01T10:00:00",
        },
        {
            "external_message_id": "gmail-2",
            "direction": "inbound",
            "sender_email": "partner@northstar.vc",
            "sender_name": "Emily Chen",
            "subject": "Pass for now",
            "body_text": "Hard pass for us, but happy to make intros.",
            "sent_at": "2026-04-02T10:00:00",
        },
    ]

    result = GmailBackfillWorkflow(db_session).import_history(messages)

    assert result["imported_messages"] == 2
    assert db_session.query(Contact).count() == 1
    assert db_session.query(ContactAlias).count() == 2
    assert db_session.query(ConversationCluster).count() == 1
    assert db_session.query(Message).count() == 2
    state = result["states"][0]
    assert state.hard_pass is True
    assert state.meeting_status == "mentioned"
    assert state.next_recommended_action == "one_time_intro_ask"
    assert result["action_log_count"] >= 2


def test_gmail_backfill_auto_processes_new_investor_inbound_once(db_session: Session) -> None:
    messages = [
        {
            "external_message_id": "gmail-investor-refresh-1",
            "direction": "inbound",
            "sender_email": "rish.personal@gmail.com",
            "sender_name": "Rish Investor",
            "subject": "Investor follow-up",
            "body_text": "I am an investor checking back on the fundraise. Can you send the latest update?",
            "sent_at": "2026-04-13T18:20:00",
        }
    ]

    result = GmailBackfillWorkflow(db_session).import_history(messages, auto_process_inbound=True)

    assert result["imported_messages"] == 1
    assert result["auto_processed"] == 1
    outbound = db_session.query(Message).filter_by(direction="outbound").one()
    assert outbound.provider_source == "inkbox"
    assert outbound.sender_email == "investor@inkbox.local"
    assert outbound.recipient_json == ["rish.personal@gmail.com"]
    assert "founder@inkbox.local" in outbound.cc_json

    duplicate = GmailBackfillWorkflow(db_session).import_history(messages, auto_process_inbound=True)

    assert duplicate["imported_messages"] == 0
    assert duplicate["skipped_duplicates"] == 1
    assert db_session.query(Message).filter_by(direction="outbound").count() == 1


def test_gmail_backfill_auto_processes_existing_unreplied_inbound_once(db_session: Session) -> None:
    messages = [
        {
            "external_message_id": "gmail-investor-existing-1",
            "direction": "inbound",
            "sender_email": "rish.personal@gmail.com",
            "sender_name": "Rish Investor",
            "subject": "Investor follow-up",
            "body_text": "Investor here. Can you send the latest update?",
            "sent_at": "2026-04-13T18:25:00",
        }
    ]

    first_import = GmailBackfillWorkflow(db_session).import_history(messages)
    replay = GmailBackfillWorkflow(db_session).import_history(messages, auto_process_inbound=True)
    replay_again = GmailBackfillWorkflow(db_session).import_history(messages, auto_process_inbound=True)

    assert first_import["imported_messages"] == 1
    assert replay["imported_messages"] == 0
    assert replay["skipped_duplicates"] == 1
    assert replay["auto_processed"] == 1
    assert replay_again["auto_processed"] == 0
    assert db_session.query(Message).filter_by(direction="outbound").count() == 1


def test_gmail_backfill_promotes_existing_unknown_investment_email_to_investor(db_session: Session) -> None:
    messages = [
        {
            "external_message_id": "gmail-investment-existing-1",
            "direction": "inbound",
            "sender_email": "soldwithsweeneyfordeployment@gmail.com",
            "sender_name": "Sold With Sweeney",
            "subject": "Investment",
            "body_text": "I want to invest a million dollars in your company",
            "sent_at": "2026-04-13T18:30:00",
        }
    ]
    GmailBackfillWorkflow(db_session).import_history(messages)
    thread = db_session.query(Thread).one()
    contact = db_session.query(Contact).one()
    thread.role_track = "unknown"
    contact.contact_type = "unknown"
    db_session.add_all([thread, contact])
    db_session.commit()

    result = GmailBackfillWorkflow(db_session).import_history(messages, auto_process_inbound=True)

    db_session.refresh(thread)
    db_session.refresh(contact)
    outbound = db_session.query(Message).filter_by(direction="outbound").one()
    assert result["auto_processed"] == 1
    assert thread.role_track == "investor"
    assert contact.contact_type == "investor"
    assert outbound.sender_email == "investor@inkbox.local"
    assert outbound.recipient_json == ["soldwithsweeneyfordeployment@gmail.com"]
    assert "founder@inkbox.local" in outbound.cc_json


def test_gmail_backfill_retries_investor_reply_after_failed_inkbox_send(db_session: Session) -> None:
    messages = [
        {
            "external_message_id": "gmail-investment-provider-error-1",
            "direction": "inbound",
            "sender_email": "soldwithsweeneyfordeployment@gmail.com",
            "sender_name": "Sold With Sweeney",
            "subject": "Investment",
            "body_text": "I want to invest a million dollars in your company",
            "sent_at": "2026-04-13T18:30:00",
        }
    ]
    first = GmailBackfillWorkflow(db_session).import_history(messages, auto_process_inbound=True)
    thread = db_session.query(Thread).one()
    send_log = db_session.query(ActionLog).filter_by(action_type="investor_email_sent").one()
    send_log.result_status = "provider_error"
    send_log.action_payload_json = {
        **send_log.action_payload_json,
        "inkbox_live_requested": True,
        "inkbox_live_sent": False,
        "inkbox_live_error": "422 Unprocessable Entity",
    }
    db_session.add(send_log)
    db_session.commit()

    retry = GmailBackfillWorkflow(db_session).import_history(messages, auto_process_inbound=True)

    assert first["auto_processed"] == 1
    assert retry["imported_messages"] == 0
    assert retry["skipped_duplicates"] == 1
    assert retry["auto_processed"] == 1
    assert db_session.query(Message).filter_by(thread_id=thread.id, direction="outbound").count() == 2


def test_alias_resolution_links_alternate_email_to_same_cluster(db_session: Session) -> None:
    resolver = ContactResolutionService(db_session)
    first = resolver.resolve_or_create(
        email="emily@northstar.vc",
        display_name="Emily Chen",
        role_track="investor",
    )
    second = resolver.resolve_or_create(
        email="emily.partner@northstar.vc",
        display_name="Emily Chen",
        role_track="investor",
    )

    assert first.contact.id == second.contact.id
    assert first.cluster.id == second.cluster.id
    aliases = db_session.query(ContactAlias).filter_by(contact_id=first.contact.id).all()
    assert {alias.email for alias in aliases} == {
        "emily@northstar.vc",
        "emily.partner@northstar.vc",
    }


def test_telegram_founder_commands_parse_and_execute(db_session: Session) -> None:
    workflow = GmailBackfillWorkflow(db_session)
    workflow.import_history(
        [
            {
                "external_message_id": "gmail-command-1",
                "direction": "inbound",
                "sender_email": "emily@northstar.vc",
                "sender_name": "Emily Chen",
                "subject": "Deck",
                "body_text": "Please send the deck.",
            }
        ]
    )
    service = TelegramCommandService(db_session)

    commands = {
        "update me": "summary",
        "daily summary": "summary",
        "what needs me": "needs_attention",
        "status on Emily": "status",
        "email Emily the deck": "email_deck",
        "email Emily: Great to reconnect": "email_custom",
        "follow up with Emily": "follow_up",
        "pause Emily": "pause",
        "resume Emily": "resume",
        "send calendar link to Emily": "send_calendar_link",
        "call Emily": "call",
    }

    for text, expected_command in commands.items():
        parsed = service.parse(text)
        result = service.execute(text)
        assert parsed.command == expected_command
        assert result["status"] in {"sent", "paused", "resumed", "summary", "needs_attention", "status", "call_scheduled"}
        assert result["confirmation"]


def test_inbound_investor_email_auto_replies_from_inkbox_with_founder_cc(db_session: Session) -> None:
    result = InboundEmailWorkflow(db_session).process(
        {
            "external_message_id": "investor-inbound-1",
            "sender_email": "rish@northstar.vc",
            "sender_name": "Rish Investor",
            "subject": "PLMBR investor note",
            "body_text": "Can you send me the latest update?",
            "external_thread_id": "investor-thread-1",
        }
    )

    assert result["status"] == "auto_replied"
    outbound = db_session.query(Message).filter_by(direction="outbound").one()
    assert outbound.provider_source == "inkbox"
    assert outbound.sender_email == "investor@inkbox.local"
    assert outbound.recipient_json == ["rish@northstar.vc"]
    assert "founder@inkbox.local" in outbound.cc_json


def test_inbound_investor_email_uses_operator_settings_founder_cc(db_session: Session) -> None:
    settings = db_session.query(UserConfig).one()
    settings.email = "rishierish@plmbr.app"
    db_session.add(settings)
    db_session.commit()

    result = InboundEmailWorkflow(db_session).process(
        {
            "external_message_id": "investor-inbound-settings-cc-1",
            "sender_email": "rish@northstar.vc",
            "sender_name": "Rish Investor",
            "subject": "PLMBR investor note",
            "body_text": "Can you send me the latest update?",
            "external_thread_id": "investor-thread-settings-1",
        }
    )

    assert result["status"] == "auto_replied"
    outbound = db_session.query(Message).filter_by(direction="outbound").one()
    assert outbound.cc_json == ["rishierish@plmbr.app"]


def test_inbound_personal_email_with_investor_signal_uses_investor_track(db_session: Session) -> None:
    result = InboundEmailWorkflow(db_session).process(
        {
            "external_message_id": "investor-personal-inbound-1",
            "sender_email": "rish.personal@gmail.com",
            "sender_name": "Rish Personal",
            "subject": "Investor follow-up",
            "body_text": "I am interested as an investor. Can you send the latest update?",
            "external_thread_id": "investor-personal-thread-1",
        }
    )

    assert result["status"] == "auto_replied"
    outbound = db_session.query(Message).filter_by(direction="outbound").one()
    assert outbound.recipient_json == ["rish.personal@gmail.com"]
    assert "founder@inkbox.local" in outbound.cc_json
