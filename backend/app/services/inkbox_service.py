from typing import Any
from urllib.parse import quote

import httpx

from backend.app.config import get_settings


class InkboxService:
    def __init__(
        self,
        *,
        api_key: str | None = None,
        http_client: Any | None = None,
        identity_base_url: str = "https://inkbox.ai/api/v1/identities",
        mail_base_url: str = "https://inkbox.ai/api/v1/mail",
        phone_base_url: str = "https://inkbox.ai/api/v1/phone",
        timeout_seconds: float = 30.0,
    ):
        settings = get_settings()
        self.api_key = api_key if api_key is not None else settings.inkbox_api_key
        self.identity_base_url = identity_base_url.rstrip("/")
        self.mail_base_url = mail_base_url.rstrip("/")
        self.phone_base_url = phone_base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.http_client = http_client or httpx.Client(timeout=timeout_seconds)

    def normalize_identity_track(self, mailbox_or_identity: str | None) -> str:
        value = (mailbox_or_identity or "").lower()
        if "sales" in value:
            return "sales"
        if "investor" in value:
            return "investor"
        return "unknown"

    def list_identities(self) -> list[dict[str, Any]]:
        data = self._request("GET", self.identity_base_url)
        return data if isinstance(data, list) else data.get("items", [])

    def get_identity(self, agent_handle: str) -> dict[str, Any]:
        return self._request("GET", f"{self.identity_base_url}/{self._quote(agent_handle)}")

    def create_identity(
        self,
        agent_handle: str,
        *,
        mailbox: dict[str, Any] | None = None,
        phone_number: dict[str, Any] | None = None,
        vault_secret_ids: str | list[str] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"agent_handle": self._handle(agent_handle)}
        if mailbox:
            payload["mailbox"] = mailbox
        if phone_number:
            payload["phone_number"] = phone_number
        if vault_secret_ids:
            payload["vault_secret_ids"] = vault_secret_ids
        return self._request("POST", self.identity_base_url, json=payload)

    def list_mailboxes(self) -> list[dict[str, Any]]:
        data = self._request("GET", f"{self.mail_base_url}/mailboxes")
        return data if isinstance(data, list) else data.get("items", [])

    def create_mailbox(
        self,
        agent_handle: str,
        *,
        display_name: str | None = None,
        email_local_part: str | None = None,
        webhook_url: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"agent_handle": self._handle(agent_handle)}
        if display_name:
            payload["display_name"] = display_name
        if email_local_part:
            payload["email_local_part"] = email_local_part
        if webhook_url:
            payload["webhook_url"] = webhook_url
        return self._request("POST", f"{self.mail_base_url}/mailboxes", json=payload)

    def assign_mailbox(self, agent_handle: str, mailbox_id: str) -> dict[str, Any]:
        return self._request(
            "POST",
            f"{self.identity_base_url}/{self._quote(self._handle(agent_handle))}/mailbox",
            json={"mailbox_id": mailbox_id},
        )

    def list_phone_numbers(self) -> list[dict[str, Any]]:
        data = self._request("GET", f"{self.phone_base_url}/numbers")
        return data if isinstance(data, list) else data.get("items", [])

    def provision_phone_number(
        self,
        agent_handle: str,
        *,
        number_type: str = "toll_free",
        state: str | None = None,
        incoming_call_action: str = "auto_reject",
        client_websocket_url: str | None = None,
        incoming_call_webhook_url: str | None = None,
        incoming_text_webhook_url: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "agent_handle": self._handle(agent_handle),
            "type": number_type,
            "incoming_call_action": incoming_call_action,
        }
        if state:
            payload["state"] = state
        if client_websocket_url:
            payload["client_websocket_url"] = client_websocket_url
        if incoming_call_webhook_url:
            payload["incoming_call_webhook_url"] = incoming_call_webhook_url
        if incoming_text_webhook_url:
            payload["incoming_text_webhook_url"] = incoming_text_webhook_url
        return self._request("POST", f"{self.phone_base_url}/numbers", json=payload)

    def assign_phone_number(self, agent_handle: str, phone_number_id: str) -> dict[str, Any]:
        return self._request(
            "POST",
            f"{self.identity_base_url}/{self._quote(self._handle(agent_handle))}/phone_number",
            json={"phone_number_id": phone_number_id},
        )

    def send_email(
        self,
        mailbox_email: str,
        *,
        to: list[str],
        subject: str,
        body_text: str,
        cc: list[str] | None = None,
        bcc: list[str] | None = None,
        body_html: str | None = None,
        in_reply_to_message_id: str | None = None,
        attachments: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "recipients": {
                "to": to,
                "cc": cc or [],
                "bcc": bcc or [],
            },
            "subject": subject,
            "body_text": body_text,
        }
        if body_html:
            payload["body_html"] = body_html
        if in_reply_to_message_id:
            payload["in_reply_to_message_id"] = in_reply_to_message_id
        if attachments:
            payload["attachments"] = attachments
        return self._request(
            "POST",
            f"{self.mail_base_url}/mailboxes/{self._quote(mailbox_email)}/messages",
            json=payload,
        )

    def place_call(
        self,
        *,
        from_number: str,
        to_number: str,
        client_websocket_url: str | None = None,
    ) -> dict[str, Any]:
        payload = {
            "from_number": self.normalize_phone_e164(from_number),
            "to_number": self.normalize_phone_e164(to_number),
        }
        if client_websocket_url:
            payload["client_websocket_url"] = client_websocket_url
        return self._request("POST", f"{self.phone_base_url}/place-call", json=payload)

    @staticmethod
    def normalize_phone_e164(value: str | None) -> str:
        text = str(value or "").strip()
        if text.startswith("+") and text[1:].isdigit():
            return text
        digits = "".join(ch for ch in text if ch.isdigit())
        if len(digits) == 10:
            return f"+1{digits}"
        if len(digits) == 11 and digits.startswith("1"):
            return f"+{digits}"
        return text

    def _request(self, method: str, url: str, *, json: dict[str, Any] | None = None) -> Any:
        if not self.api_key:
            raise RuntimeError("INKBOX_API_KEY is required for live Inkbox requests")
        response = self.http_client.request(
            method,
            url,
            headers={"X-API-Key": self.api_key, "Content-Type": "application/json"},
            json=json,
            timeout=self.timeout_seconds,
        )
        response.raise_for_status()
        if response.status_code == 204 or not response.content:
            return {}
        return response.json()

    def _quote(self, value: str) -> str:
        return quote(str(value).strip(), safe="")

    def _handle(self, value: str) -> str:
        return str(value or "").strip().lstrip("@")
