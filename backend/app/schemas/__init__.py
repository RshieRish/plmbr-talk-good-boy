from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class GmailMessageIn(BaseModel):
    external_message_id: str | None = None
    direction: str = "inbound"
    sender_email: str
    sender_name: str | None = None
    subject: str | None = None
    body_text: str = ""
    sent_at: str | None = None
    received_at: str | None = None
    recipients: list[str] = Field(default_factory=list)
    cc: list[str] = Field(default_factory=list)


class GmailImportRequest(BaseModel):
    messages: list[GmailMessageIn]


class FounderCommandRequest(BaseModel):
    text: str


class EmailWebhookRequest(BaseModel):
    external_message_id: str | None = None
    external_thread_id: str | None = None
    sender_email: str
    sender_name: str | None = None
    subject: str | None = None
    body_text: str = ""
    recipients: list[str] = Field(default_factory=list)
    cc: list[str] = Field(default_factory=list)


class CallWebhookRequest(BaseModel):
    external_call_id: str | None = None
    from_number: str | None = None
    contact_email: str | None = None
    contact_name: str | None = None
    transcript: str | None = None
    summary: str | None = None
    outcome: str | None = None


class TelegramWebhookRequest(BaseModel):
    text: str
    message_id: str | None = None


class ThreadModeRequest(BaseModel):
    mode: str


class SettingsRequest(BaseModel):
    full_name: str | None = None
    email: str | None = None
    timezone: str | None = None
    telegram_chat_id: str | None = None
    default_autonomy_mode: str | None = None
    investor_calendar_link: str | None = None
    sales_calendar_link: str | None = None
    fallback_calendar_link: str | None = None
    work_hours_start: str | None = None
    work_hours_end: str | None = None
    quiet_hours_enabled: bool | None = None
    emergency_stop_enabled: bool | None = None


class ContactOut(ORMModel):
    id: int
    full_name: str
    company_name: str | None
    primary_email: str
    contact_type: str
    source: str
    importance_score: float
    notes: str | None


class ThreadOut(ORMModel):
    id: int
    contact_id: int
    cluster_id: int | None
    role_track: str
    channel_type: str
    provider_source: str
    subject: str | None
    thread_summary: str | None
    automation_mode: str
    status: str
    paused_reason: str | None


class ActionLogOut(ORMModel):
    id: int
    contact_id: int | None
    cluster_id: int | None
    thread_id: int | None
    action_type: str
    action_payload_json: dict[str, Any]
    result_status: str
    error_text: str | None


class PendingQuestionOut(ORMModel):
    id: int
    contact_id: int | None
    cluster_id: int | None
    thread_id: int | None
    question_type: str
    question_text: str
    status: str
    suggested_options_json: list[str]
