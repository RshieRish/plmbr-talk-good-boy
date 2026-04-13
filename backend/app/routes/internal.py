import httpx
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.db import get_db
from backend.app.models import AgentIdentity, Contact, NoResponseTask, Thread
from backend.app.routes.common import serialize_action_result
from backend.app.schemas import CallWebhookRequest, FounderCommandRequest, GmailImportRequest, TelegramWebhookRequest
from backend.app.services.gmail_import_service import GmailImportService
from backend.app.services.inkbox_service import InkboxService
from backend.app.services.plmbr_demo_call_service import PlmbrDemoCallService
from backend.app.services.plmbr_replication_service import PlmbrReplicationService
from backend.app.services.telegram_service import TelegramService
from backend.app.services.action_log_service import ActionLogService
from backend.app.tools.action_tools import ActionTools
from backend.app.workflows.founder_command import FounderCommandWorkflow
from backend.app.workflows.gmail_backfill import GmailBackfillWorkflow
from backend.app.workflows.hitl_resume import HitlResumeWorkflow
from backend.app.workflows.inbound_email import InboundEmailWorkflow
from backend.app.workflows.no_response import NoResponseWorkflow
from backend.app.workflows.outbound_call import OutboundCallWorkflow

router = APIRouter(prefix="/internal", tags=["internal"])


CORE_IDENTITIES = {
    "sales": {
        "agent_handle": "inkbox-sales",
        "display_name": "Inkbox Sales Operator",
        "email_local_part": "inkbox-sales",
    },
    "investor": {
        "agent_handle": "inkbox-investor",
        "display_name": "Inkbox Investor Operator",
        "email_local_part": "inkbox-investor",
    },
}


@router.post("/import-gmail-history")
def import_gmail_history(payload: GmailImportRequest, db: Session = Depends(get_db)) -> dict:
    result = GmailBackfillWorkflow(db).import_history(payload.messages)
    clean = dict(result)
    clean["states"] = [
        {
            "id": state.id,
            "contact_id": state.contact_id,
            "cluster_id": state.cluster_id,
            "role_track": state.role_track,
            "current_stage": state.current_stage,
            "current_intent": state.current_intent,
            "hard_pass": state.hard_pass,
            "soft_pass": state.soft_pass,
            "intro_ask_sent": state.intro_ask_sent,
            "next_recommended_action": state.next_recommended_action,
        }
        for state in result["states"]
    ]
    clean["auto_process_results"] = [
        serialize_action_result(item) for item in result.get("auto_process_results", [])
    ]
    return clean


@router.post("/import-real-gmail-history")
def import_real_gmail_history(payload: dict | None = None, db: Session = Depends(get_db)) -> dict:
    payload = payload or {}
    result = GmailImportService(db).import_real_history(
        query=payload.get("query", "in:anywhere newer_than:30d"),
        max_results=int(payload.get("max_results", 25)),
        auto_process_inbound=bool(payload.get("auto_process_inbound", False)),
    )
    clean = dict(result)
    clean["states"] = [
        {
            "id": state.id,
            "contact_id": state.contact_id,
            "cluster_id": state.cluster_id,
            "role_track": state.role_track,
            "current_stage": state.current_stage,
            "current_intent": state.current_intent,
            "hard_pass": state.hard_pass,
            "soft_pass": state.soft_pass,
            "intro_ask_sent": state.intro_ask_sent,
            "next_recommended_action": state.next_recommended_action,
        }
        for state in result["states"]
    ]
    clean["auto_process_results"] = [
        serialize_action_result(item) for item in result.get("auto_process_results", [])
    ]
    return clean


@router.post("/send-real-telegram-test")
def send_real_telegram_test(payload: dict | None = None, db: Session = Depends(get_db)) -> dict:
    payload = payload or {}
    text = payload.get("text", "Inkbox Operator live Telegram smoke test.")
    log = TelegramService(db).send_confirmation(text, live=True)
    return {
        "status": "sent" if log.action_payload_json.get("live_sent") else "failed",
        "log_id": log.id,
        "telegram": log.action_payload_json.get("live_result", {}),
    }


@router.post("/send-real-gmail-test")
def send_real_gmail_test(payload: dict | None = None, db: Session = Depends(get_db)) -> dict:
    payload = payload or {}
    result = GmailImportService(db).send_real_email(
        to=payload.get("to"),
        subject=payload.get("subject", "Inkbox Operator live Gmail smoke test"),
        body=payload.get("body", "Inkbox Operator live Gmail smoke test from the local app."),
    )
    log = ActionLogService(db).log(
        "gmail_live_email_sent",
        payload={
            "provider": "gmail",
            "gmail_message_id": result.get("id"),
            "gmail_thread_id": result.get("threadId"),
            "to_self": result.get("to_self"),
        },
    )
    return {"status": "sent", "log_id": log.id, "gmail": result}


@router.get("/inkbox/status")
def inkbox_status() -> dict:
    service = InkboxService()
    try:
        identities = service.list_identities()
        mailboxes = service.list_mailboxes()
        phone_numbers = service.list_phone_numbers()
        identities = [
            service.get_identity(identity["agent_handle"]) if identity.get("agent_handle") else identity
            for identity in identities
        ]
    except Exception as exc:
        return {"status": "error", "error": str(exc)}
    return {
        "status": "ok",
        "identity_count": len(identities),
        "mailbox_count": len(mailboxes),
        "phone_number_count": len(phone_numbers),
        "identities": [_safe_identity(identity) for identity in identities],
        "mailboxes": [_safe_mailbox(mailbox) for mailbox in mailboxes],
        "phone_numbers": [_safe_phone(phone) for phone in phone_numbers],
    }


@router.post("/inkbox/provision-core-identities")
def provision_inkbox_core_identities(payload: dict | None = None, db: Session = Depends(get_db)) -> dict:
    payload = payload or {}
    include_phone = bool(payload.get("include_phone", True))
    phone_type = payload.get("phone_type", "toll_free")
    phone_state = payload.get("phone_state")
    service = InkboxService()
    results = []
    for role, spec in CORE_IDENTITIES.items():
        result = _ensure_inkbox_identity(
            db,
            service,
            role=role,
            spec=spec,
            include_phone=include_phone,
            phone_type=phone_type,
            phone_state=phone_state,
        )
        results.append(result)
    status = "ok" if all(result["status"] in {"exists", "created", "updated"} for result in results) else "partial"
    return {"status": status, "results": results}


@router.post("/inkbox/send-test-email")
def send_inkbox_test_email(payload: dict | None = None, db: Session = Depends(get_db)) -> dict:
    payload = payload or {}
    role_track = payload.get("role_track", "sales")
    to_email = payload.get("to") or get_settings().founder_email
    if not to_email or to_email.endswith(".local"):
        return {"status": "blocked", "reason": "A real recipient email is required."}
    contact, thread = _smoke_contact_thread(db, role_track=role_track, email=to_email, phone=payload.get("phone"))
    _message, log = ActionTools(db).send_email(
        contact,
        thread,
        subject=payload.get("subject", "Inkbox live email smoke test"),
        body=payload.get("body", "Inkbox live email smoke test from the local operator."),
        role_track=role_track,
        cc=payload.get("cc", []),
        action_type="inkbox_live_email_test",
    )
    return {
        "status": "sent" if log.action_payload_json.get("inkbox_live_sent") else "failed",
        "log_id": log.id,
        "inkbox": log.action_payload_json,
    }


@router.post("/inkbox/place-test-call")
def place_inkbox_test_call(payload: dict | None = None, db: Session = Depends(get_db)) -> dict:
    payload = payload or {}
    role_track = payload.get("role_track", "sales")
    to_number = payload.get("to_number")
    if not to_number:
        return {"status": "blocked", "reason": "to_number is required."}
    contact, thread = _smoke_contact_thread(
        db,
        role_track=role_track,
        email=payload.get("email", f"phone-{''.join(ch for ch in str(to_number) if ch.isdigit())}@example.test"),
        phone=to_number,
    )
    _call, log = ActionTools(db, inkbox_call_websocket_url=payload.get("client_websocket_url")).place_call(
        contact,
        thread,
        reason=payload.get("reason", "inkbox_live_call_test"),
    )
    return {
        "status": "placed" if log.action_payload_json.get("inkbox_live_placed") else "failed",
        "log_id": log.id,
        "inkbox": log.action_payload_json,
    }


@router.post("/process-inbound-email")
def process_inbound_email(payload: dict, db: Session = Depends(get_db)) -> dict:
    return serialize_action_result(InboundEmailWorkflow(db).process(payload))


@router.post("/process-no-response")
def process_no_response(db: Session = Depends(get_db)) -> list[dict]:
    return [serialize_action_result(result) for result in NoResponseWorkflow(db).process_due()]


@router.post("/process-call-result")
def process_call_result(payload: CallWebhookRequest, db: Session = Depends(get_db)) -> dict:
    return OutboundCallWorkflow(db).process_result(payload)


@router.post("/process-hitl-reply")
def process_hitl_reply(payload: TelegramWebhookRequest, db: Session = Depends(get_db)) -> dict:
    return HitlResumeWorkflow(db).process_reply(payload.text, message_reference=payload.message_id)


@router.post("/process-founder-command")
def process_founder_command(payload: FounderCommandRequest, db: Session = Depends(get_db)) -> dict:
    return FounderCommandWorkflow(db).process(payload.text)


@router.post("/plmbr/replicate-provider-outreach")
def replicate_plmbr_provider_outreach(payload: dict | None = None, db: Session = Depends(get_db)) -> dict:
    payload = payload or {}
    return PlmbrReplicationService(db).replicate_provider_outreach(
        limit=int(payload.get("limit", 50)),
        include_claimed=bool(payload.get("include_claimed", True)),
        include_unclaimed=bool(payload.get("include_unclaimed", True)),
    )


@router.post("/plmbr/real-demo-call")
def real_plmbr_demo_call(request: Request, payload: dict | None = None, db: Session = Depends(get_db)) -> dict:
    payload = payload or {}
    return PlmbrDemoCallService(db).run(
        provider_email=payload.get("provider_email", "rishabnandi@gmail.com"),
        provider_phone=payload.get("provider_phone", "9788720080"),
        provider_uuid=payload.get("provider_uuid"),
        business_name=payload.get("business_name", "Rishab Nandi Plumbing"),
        client_websocket_url=payload.get("client_websocket_url") or _plmbr_demo_websocket_url(request),
    )


@router.post("/process-no-response/{task_id}")
def process_one_no_response(task_id: int, db: Session = Depends(get_db)) -> dict:
    task = db.get(NoResponseTask, task_id)
    if task is None:
        return {"status": "missing"}
    from backend.app.services.no_response_service import NoResponseService

    return serialize_action_result(NoResponseService(db).process_task(task))


def _plmbr_demo_websocket_url(request: Request) -> str | None:
    scheme = request.headers.get("x-forwarded-proto") or request.url.scheme
    host = request.headers.get("host")
    if scheme != "https" or not host:
        return None
    return f"wss://{host}/ws/inkbox/call-agent?script=plmbr_claim"


def _ensure_inkbox_identity(
    db: Session,
    service: InkboxService,
    *,
    role: str,
    spec: dict,
    include_phone: bool,
    phone_type: str,
    phone_state: str | None,
) -> dict:
    agent_handle = spec["agent_handle"]
    warnings: list[str] = []
    identity = None
    created = False
    try:
        identity = service.get_identity(agent_handle)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code != 404:
            return {"role": role, "agent_handle": agent_handle, "status": "error", "error": str(exc)}
    except Exception as exc:
        return {"role": role, "agent_handle": agent_handle, "status": "error", "error": str(exc)}

    if identity is None:
        phone_payload = None
        if include_phone:
            phone_payload = {"type": phone_type, "incoming_call_action": "auto_reject"}
            if phone_state:
                phone_payload["state"] = phone_state
        try:
            identity = service.create_identity(
                agent_handle,
                mailbox={"display_name": spec["display_name"], "email_local_part": spec["email_local_part"]},
                phone_number=phone_payload,
            )
            created = True
        except httpx.HTTPStatusError as exc:
            if not include_phone:
                return {"role": role, "agent_handle": agent_handle, "status": "error", "error": str(exc)}
            warnings.append(f"identity_create_with_phone_failed:{exc.response.status_code}")
            identity = service.create_identity(
                agent_handle,
                mailbox={"display_name": spec["display_name"], "email_local_part": spec["email_local_part"]},
            )
            created = True
        except Exception as exc:
            return {"role": role, "agent_handle": agent_handle, "status": "error", "error": str(exc)}

    if identity.get("mailbox") is None and not identity.get("email_address"):
        try:
            service.create_mailbox(
                agent_handle,
                display_name=spec["display_name"],
                email_local_part=spec["email_local_part"],
            )
            identity = service.get_identity(agent_handle)
            warnings.append("mailbox_created")
        except Exception as exc:
            warnings.append(f"mailbox_create_failed:{exc}")

    if include_phone and identity.get("phone_number") is None:
        try:
            phone = _select_phone_number_for_role(service.list_phone_numbers(), role)
            if phone:
                identity = service.assign_phone_number(agent_handle, phone["id"])
                warnings.append("phone_number_assigned")
            else:
                service.provision_phone_number(agent_handle, number_type=phone_type, state=phone_state)
                identity = service.get_identity(agent_handle)
                warnings.append("phone_number_created")
        except Exception as exc:
            warnings.append(f"phone_number_create_failed:{exc}")

    synced = _sync_agent_identity(db, role=role, display_name=spec["display_name"], identity=identity)
    return {
        "role": role,
        "agent_handle": agent_handle,
        "status": "created" if created else "exists",
        "identity": _safe_identity(identity),
        "local_identity_id": synced.id,
        "warnings": warnings,
    }


def _sync_agent_identity(db: Session, *, role: str, display_name: str, identity: dict) -> AgentIdentity:
    agent_handle = identity.get("agent_handle") or identity.get("handle") or role
    mailbox = identity.get("mailbox") or {}
    phone_number = identity.get("phone_number") or {}
    email_address = identity.get("email_address") or mailbox.get("email_address") or mailbox.get("address") or f"{role}@inkbox.local"
    number = phone_number.get("number")
    existing = (
        db.query(AgentIdentity)
        .filter(AgentIdentity.role == role)
        .order_by(AgentIdentity.updated_at.desc())
        .first()
    )
    if existing is None:
        existing = AgentIdentity(
            name=display_name,
            inkbox_identity_id=agent_handle,
            mailbox_id=str(mailbox.get("id") or email_address),
            phone_number_id=str(phone_number.get("id") or "") or None,
            email_address=email_address,
            phone_number=number,
            role=role,
            active=True,
        )
    existing.name = display_name
    existing.inkbox_identity_id = agent_handle
    existing.mailbox_id = str(mailbox.get("id") or email_address)
    existing.phone_number_id = str(phone_number.get("id") or "") or None
    existing.email_address = email_address
    existing.phone_number = number
    existing.active = True
    db.add(existing)
    db.commit()
    db.refresh(existing)
    return existing


def _select_phone_number_for_role(phone_numbers: list[dict], role: str) -> dict | None:
    active_numbers = [phone for phone in phone_numbers if phone.get("status") == "active" and phone.get("id")]
    if not active_numbers:
        return None
    ordered = sorted(active_numbers, key=lambda phone: str(phone.get("created_at") or ""))
    if role == "sales":
        return ordered[0]
    if len(ordered) > 1:
        return ordered[-1]
    return ordered[0]


def _smoke_contact_thread(db: Session, *, role_track: str, email: str, phone: str | None) -> tuple[Contact, Thread]:
    contact = db.query(Contact).filter(Contact.primary_email == email).first()
    if contact is None:
        contact = Contact(
            full_name="Inkbox Smoke Test",
            primary_email=email,
            phone=phone,
            contact_type=role_track,
            source="inkbox_live_smoke",
        )
        db.add(contact)
        db.flush()
    else:
        contact.phone = phone or contact.phone
    thread = (
        db.query(Thread)
        .filter(Thread.contact_id == contact.id, Thread.role_track == role_track, Thread.subject == "Inkbox smoke test")
        .first()
    )
    if thread is None:
        thread = Thread(
            contact_id=contact.id,
            role_track=role_track,
            channel_type="email",
            provider_source="inkbox",
            subject="Inkbox smoke test",
            status="active",
        )
        db.add(thread)
    db.commit()
    db.refresh(contact)
    db.refresh(thread)
    return contact, thread


def _safe_identity(identity: dict) -> dict:
    mailbox = identity.get("mailbox") or {}
    phone_number = identity.get("phone_number") or {}
    return {
        "id": identity.get("id"),
        "agent_handle": identity.get("agent_handle"),
        "email_address": identity.get("email_address"),
        "status": identity.get("status"),
        "mailbox": _safe_mailbox(mailbox) if mailbox else None,
        "phone_number": _safe_phone(phone_number) if phone_number else None,
    }


def _safe_mailbox(mailbox: dict) -> dict:
    return {
        "id": mailbox.get("id"),
        "email_address": mailbox.get("email_address") or mailbox.get("address"),
        "display_name": mailbox.get("display_name"),
        "status": mailbox.get("status"),
    }


def _safe_phone(phone: dict) -> dict:
    return {
        "id": phone.get("id"),
        "number": phone.get("number"),
        "type": phone.get("type"),
        "status": phone.get("status"),
        "incoming_call_action": phone.get("incoming_call_action"),
        "client_websocket_url": phone.get("client_websocket_url"),
    }
