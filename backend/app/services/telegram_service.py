import json
from urllib import error, parse, request

from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.tools.action_tools import ActionTools


class TelegramService:
    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()

    def send_confirmation(self, text: str, *, live: bool = False) -> object:
        live_result = self.send_live_message(text) if live else None
        return ActionTools(self.db).send_telegram(
            text,
            action_type="telegram_confirmation",
            live_requested=live,
            live_result=live_result,
        )

    def send_live_message(self, text: str) -> dict:
        if not self.settings.telegram_bot_token:
            return {"ok": False, "error": "TELEGRAM_BOT_TOKEN is not configured"}
        if not self.settings.telegram_chat_id:
            return {"ok": False, "error": "TELEGRAM_CHAT_ID is not configured"}
        url = f"https://api.telegram.org/bot{self.settings.telegram_bot_token}/sendMessage"
        body = parse.urlencode(
            {
                "chat_id": self.settings.telegram_chat_id,
                "text": text,
                "disable_web_page_preview": "true",
            }
        ).encode("utf-8")
        req = request.Request(url, data=body, method="POST")
        try:
            with request.urlopen(req, timeout=15) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except error.HTTPError as exc:
            payload = {"ok": False, "status": exc.code, "error": exc.read().decode("utf-8", errors="replace")}
        except error.URLError as exc:
            payload = {"ok": False, "error": str(exc.reason)}
        if payload.get("ok") and isinstance(payload.get("result"), dict):
            result = payload["result"]
            payload["result"] = {
                "message_id": result.get("message_id"),
                "date": result.get("date"),
                "chat": {"id": result.get("chat", {}).get("id"), "type": result.get("chat", {}).get("type")},
            }
        return payload
