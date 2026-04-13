from typing import Any
import base64
from email.message import EmailMessage
from email.utils import parseaddr, parsedate_to_datetime
from urllib import parse

import httpx
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.workflows.gmail_backfill import GmailBackfillWorkflow


class GmailImportService:
    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()

    def import_history(self, messages: list[Any]) -> dict:
        return GmailBackfillWorkflow(self.db).import_history(messages)

    def import_real_history(
        self,
        *,
        query: str = "in:anywhere newer_than:30d",
        max_results: int = 25,
        auto_process_inbound: bool = False,
    ) -> dict:
        access_token = self._access_token()
        gmail_messages = self._fetch_messages(access_token, query=query, max_results=max_results)
        result = self.import_messages_from_gmail_api(gmail_messages, auto_process_inbound=auto_process_inbound)
        result["gmail_query"] = query
        result["gmail_fetched_messages"] = len(gmail_messages)
        return result

    def send_real_email(
        self,
        *,
        to: str | None = None,
        subject: str = "Inkbox Operator live Gmail smoke test",
        body: str = "Inkbox Operator live Gmail smoke test.",
    ) -> dict[str, Any]:
        access_token = self._access_token()
        profile = self._gmail_json(access_token, "https://gmail.googleapis.com/gmail/v1/users/me/profile")
        sender = profile["emailAddress"]
        recipient = to or sender
        message = EmailMessage()
        message["To"] = recipient
        message["From"] = sender
        message["Subject"] = subject
        message.set_content(body)
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
        response = httpx.post(
            "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
            headers={"Authorization": f"Bearer {access_token}"},
            json={"raw": raw},
            timeout=20,
        )
        response.raise_for_status()
        payload = response.json()
        return {
            "ok": True,
            "id": payload.get("id"),
            "threadId": payload.get("threadId"),
            "labelIds": payload.get("labelIds", []),
            "to_self": recipient == sender,
        }

    def import_messages_from_gmail_api(self, gmail_messages: list[dict[str, Any]], *, auto_process_inbound: bool = False) -> dict:
        normalized = [self._normalize_gmail_message(message) for message in gmail_messages]
        return GmailBackfillWorkflow(self.db).import_history(normalized, auto_process_inbound=auto_process_inbound)

    def _access_token(self) -> str:
        client_id = self.settings.gmail_agent_client_id or self.settings.google_client_id
        client_secret = self.settings.gmail_agent_client_secret or self.settings.google_client_secret
        refresh_token = self.settings.gmail_agent_refresh_token
        if not client_id or not client_secret or not refresh_token:
            raise RuntimeError("Gmail OAuth is not configured. Set GMAIL_AGENT_CLIENT_ID, GMAIL_AGENT_CLIENT_SECRET, and GMAIL_AGENT_REFRESH_TOKEN.")
        try:
            response = httpx.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token",
                },
                timeout=20,
            )
            response.raise_for_status()
            payload = response.json()
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Gmail OAuth token exchange failed: {exc}") from exc
        if "access_token" not in payload:
            raise RuntimeError("Gmail OAuth token exchange returned no access_token")
        return payload["access_token"]

    def _fetch_messages(self, access_token: str, *, query: str, max_results: int) -> list[dict[str, Any]]:
        params = parse.urlencode({"q": query, "maxResults": str(max_results)})
        list_url = f"https://gmail.googleapis.com/gmail/v1/users/me/messages?{params}"
        ids_payload = self._gmail_json(access_token, list_url)
        messages = []
        for item in ids_payload.get("messages", []):
            message_id = item["id"]
            url = f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{message_id}?format=full"
            messages.append(self._gmail_json(access_token, url))
        return messages

    def _gmail_json(self, access_token: str, url: str) -> dict[str, Any]:
        try:
            response = httpx.get(url, headers={"Authorization": f"Bearer {access_token}"}, timeout=20)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Gmail API request failed: {exc}") from exc

    def _normalize_gmail_message(self, message: dict[str, Any]) -> dict[str, Any]:
        payload = message.get("payload", {})
        headers = {item.get("name", "").lower(): item.get("value", "") for item in payload.get("headers", [])}
        label_ids = set(message.get("labelIds", []))
        direction = "outbound" if "SENT" in label_ids else "inbound"
        from_name, from_email = parseaddr(headers.get("from", ""))
        to_name, to_email = parseaddr(headers.get("to", ""))
        sender_name = from_name
        sender_email = from_email
        if direction == "outbound" and to_email:
            sender_name = to_name or to_email.split("@")[0]
            sender_email = to_email
        body_text = self._body_text(payload) or message.get("snippet", "")
        date_header = headers.get("date")
        sent_at = None
        if date_header:
            try:
                sent_at = parsedate_to_datetime(date_header).isoformat()
            except (TypeError, ValueError):
                sent_at = None
        return {
            "external_message_id": message.get("id"),
            "direction": direction,
            "sender_email": sender_email,
            "sender_name": sender_name or None,
            "subject": headers.get("subject"),
            "body_text": body_text,
            "sent_at": sent_at,
            "recipients": [to_email] if to_email else [],
            "cc": [addr.strip() for addr in headers.get("cc", "").split(",") if addr.strip()],
        }

    def _body_text(self, payload: dict[str, Any]) -> str:
        data = payload.get("body", {}).get("data")
        mime_type = payload.get("mimeType")
        if data and (mime_type == "text/plain" or not payload.get("parts")):
            return self._decode_base64url(data)
        for part in payload.get("parts", []) or []:
            if part.get("mimeType") == "text/plain" and part.get("body", {}).get("data"):
                return self._decode_base64url(part["body"]["data"])
        for part in payload.get("parts", []) or []:
            nested = self._body_text(part)
            if nested:
                return nested
        return ""

    def _decode_base64url(self, data: str) -> str:
        padded = data + ("=" * (-len(data) % 4))
        return base64.urlsafe_b64decode(padded.encode("utf-8")).decode("utf-8", errors="replace")
