from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.db import get_db
from backend.app.models import Contact, Thread
from backend.app.routes.common import serialize_action_result
from backend.app.schemas import ContactOut
from backend.app.services.conversation_cluster_service import ConversationClusterService
from backend.app.services.investor_policy_service import InvestorPolicyService
from backend.app.services.sales_policy_service import SalesPolicyService
from backend.app.tools.action_tools import ActionTools

router = APIRouter(prefix="/api/contacts", tags=["contacts"])


@router.get("", response_model=list[ContactOut])
def list_contacts(db: Session = Depends(get_db)) -> list[Contact]:
    return db.query(Contact).order_by(Contact.updated_at.desc()).all()


@router.get("/{contact_id}")
def get_contact(contact_id: int, db: Session = Depends(get_db)) -> dict:
    contact = db.get(Contact, contact_id)
    if contact is None:
        raise HTTPException(status_code=404, detail="Contact not found")
    threads = db.query(Thread).filter(Thread.contact_id == contact.id).all()
    return {
        "id": contact.id,
        "full_name": contact.full_name,
        "company_name": contact.company_name,
        "primary_email": contact.primary_email,
        "contact_type": contact.contact_type,
        "threads": [{"id": thread.id, "subject": thread.subject, "status": thread.status} for thread in threads],
    }


@router.post("/{contact_id}/send-followup")
def send_followup(contact_id: int, db: Session = Depends(get_db)) -> dict:
    contact = db.get(Contact, contact_id)
    if contact is None:
        raise HTTPException(status_code=404, detail="Contact not found")
    thread = _thread_for(db, contact)
    if thread.role_track == "sales":
        result = SalesPolicyService(db).send_followup(contact, thread, reason="manual_api")
    else:
        result = InvestorPolicyService(db).send_followup(contact, thread, reason="manual_api")
    return serialize_action_result(result)


@router.post("/{contact_id}/place-call")
def place_call(contact_id: int, db: Session = Depends(get_db)) -> dict:
    contact = db.get(Contact, contact_id)
    if contact is None:
        raise HTTPException(status_code=404, detail="Contact not found")
    thread = _thread_for(db, contact)
    call, log = ActionTools(db).place_call(contact, thread, reason="manual_api")
    return {"status": "call_scheduled", "call_id": call.id, "log_id": log.id}


def _thread_for(db: Session, contact: Contact) -> Thread:
    thread = db.query(Thread).filter(Thread.contact_id == contact.id).order_by(Thread.updated_at.desc()).first()
    if thread:
        return thread
    cluster = ConversationClusterService(db).get_or_create_for_contact(contact, role_track=contact.contact_type)
    thread = Thread(
        contact_id=contact.id,
        cluster_id=cluster.id,
        role_track=contact.contact_type,
        channel_type="email",
        provider_source="inkbox",
        subject="Manual follow-up",
        status="active",
    )
    db.add(thread)
    db.commit()
    db.refresh(thread)
    return thread
