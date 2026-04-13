from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.db import get_db
from backend.app.routes.common import serialize_action_result
from backend.app.schemas import CallWebhookRequest, EmailWebhookRequest, TelegramWebhookRequest
from backend.app.services.telegram_command_service import TelegramCommandService
from backend.app.workflows.hitl_resume import HitlResumeWorkflow
from backend.app.workflows.inbound_email import InboundEmailWorkflow
from backend.app.workflows.outbound_call import OutboundCallWorkflow

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/inkbox/email")
def inkbox_email(payload: EmailWebhookRequest, db: Session = Depends(get_db)) -> dict:
    return serialize_action_result(InboundEmailWorkflow(db).process(payload))


@router.post("/inkbox/call")
def inkbox_call(payload: CallWebhookRequest, db: Session = Depends(get_db)) -> dict:
    return OutboundCallWorkflow(db).process_result(payload)


@router.post("/telegram")
def telegram(payload: TelegramWebhookRequest, db: Session = Depends(get_db)) -> dict:
    parsed = TelegramCommandService(db).parse(payload.text)
    if parsed.command == "unknown":
        return HitlResumeWorkflow(db).process_reply(payload.text, message_reference=payload.message_id)
    return TelegramCommandService(db).execute(payload.text)
