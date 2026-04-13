import asyncio
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.db import Base, engine
from backend.app.models import AgentIdentity, UserConfig
from backend.app.routes import contacts, internal, logs, settings, threads, webhooks

STATIC_DIR = Path(__file__).resolve().parents[1] / "static"
INKBOX_TTS_REPLY_DELAY_SECONDS = 0.35

app = FastAPI(title="Inkbox Operator", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(contacts.router)
app.include_router(threads.router)
app.include_router(logs.router)
app.include_router(settings.router)
app.include_router(webhooks.router)
app.include_router(internal.router)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)
    with Session(engine) as db:
        seed_defaults(db)


@app.get("/", response_class=HTMLResponse)
def operator_console() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "inkbox-operator"}


@app.websocket("/ws/inkbox/call-agent")
async def inkbox_call_agent(websocket: WebSocket) -> None:
    await websocket.accept(
        headers=[
            (b"X-Use-Inkbox-Text-To-Speech", b"true"),
            (b"X-Use-Inkbox-Speech-To-Text", b"true"),
        ]
    )
    script = websocket.query_params.get("script")
    reply_count = 0
    try:
        while True:
            event = await websocket.receive_json()
            event_type = _inkbox_event_type(event)
            print(f"INKBOX_CALL_AGENT_IN event_type={event_type} keys={sorted(event.keys())}", flush=True)
            if event_type == "transcript" and event.get("is_final", True):
                reply_count += 1
                transcript_text = str(event.get("text") or event.get("transcript") or "").strip()
                await asyncio.sleep(INKBOX_TTS_REPLY_DELAY_SECONDS)
                await _inkbox_send_text(
                    websocket,
                    _inkbox_reply_text(script),
                    _inkbox_reply_turn_id(event, reply_count),
                )
                if "bye" in transcript_text.lower() or "hang up" in transcript_text.lower():
                    await websocket.send_json({"event": "stop"})
            elif event_type == "stop":
                break
    except WebSocketDisconnect:
        return


def _inkbox_event_type(event: dict) -> str:
    return str(event.get("event") or event.get("type") or "").lower()


def _inkbox_reply_text(script: str | None) -> str:
    if script == "plmbr_claim":
        return "Hi, this is PLMBR. I am calling to help you claim your provider account."
    return "I can hear you now. Inkbox text to speech is live."


async def _inkbox_send_text(websocket: WebSocket, text: str, turn_id: str) -> None:
    print(f"INKBOX_CALL_AGENT_OUT event_type=text chars={len(text)}", flush=True)
    for payload in _inkbox_text_events(text, turn_id):
        await websocket.send_json(payload)


def _inkbox_reply_turn_id(event: dict, reply_count: int) -> str:
    inbound_turn_id = str(event.get("turn_id") or "").strip()
    return inbound_turn_id or f"agent_{reply_count}"


def _inkbox_text_events(text: str, turn_id: str) -> list[dict]:
    return [
        {"event": "text", "delta": text, "done": False, "turn_id": turn_id},
        {"event": "text", "done": True, "turn_id": turn_id},
    ]


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    return Response(status_code=204)


def seed_defaults(db: Session) -> None:
    settings = get_settings()
    config = db.query(UserConfig).first()
    if config is None:
        config = UserConfig(
            full_name=settings.founder_full_name,
            email=settings.founder_email,
            timezone=settings.default_timezone,
            telegram_chat_id=settings.telegram_chat_id,
            investor_calendar_link=settings.investor_calendar_link,
            sales_calendar_link=settings.sales_calendar_link,
            fallback_calendar_link=settings.fallback_calendar_link,
            work_hours_start=settings.work_hours_start,
            work_hours_end=settings.work_hours_end,
            quiet_hours_enabled=settings.quiet_hours_enabled,
            emergency_stop_enabled=settings.emergency_stop_enabled,
        )
        db.add(config)
    identities = {identity.role for identity in db.query(AgentIdentity).all()}
    if "investor" not in identities:
        db.add(
            AgentIdentity(
                name="Inkbox Investor Operator",
                inkbox_identity_id="inkbox-investor",
                mailbox_id="investor-mailbox",
                phone_number_id="investor-phone",
                email_address="investor@inkbox.local",
                phone_number="+15550001001",
                role="investor",
                active=True,
            )
        )
    if "sales" not in identities:
        db.add(
            AgentIdentity(
                name="Inkbox Sales Operator",
                inkbox_identity_id="inkbox-sales",
                mailbox_id="sales-mailbox",
                phone_number_id="sales-phone",
                email_address="sales@inkbox.local",
                phone_number="+15550001002",
                role="sales",
                active=True,
            )
        )
    db.commit()
