from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class UserConfig(Base, TimestampMixin):
    __tablename__ = "user_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(255), default="Inkbox Founder")
    email: Mapped[str] = mapped_column(String(255), default="founder@inkbox.local")
    timezone: Mapped[str] = mapped_column(String(80), default="America/New_York")
    telegram_chat_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    default_autonomy_mode: Mapped[str] = mapped_column(String(50), default="autonomous")
    investor_calendar_link: Mapped[str | None] = mapped_column(String(500), nullable=True)
    sales_calendar_link: Mapped[str | None] = mapped_column(String(500), nullable=True)
    fallback_calendar_link: Mapped[str | None] = mapped_column(String(500), nullable=True)
    work_hours_start: Mapped[str] = mapped_column(String(20), default="09:00")
    work_hours_end: Mapped[str] = mapped_column(String(20), default="18:00")
    quiet_hours_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    emergency_stop_enabled: Mapped[bool] = mapped_column(Boolean, default=False)


class AgentIdentity(Base, TimestampMixin):
    __tablename__ = "agent_identities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    inkbox_identity_id: Mapped[str] = mapped_column(String(255), unique=True)
    mailbox_id: Mapped[str] = mapped_column(String(255))
    phone_number_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    email_address: Mapped[str] = mapped_column(String(255))
    phone_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    role: Mapped[str] = mapped_column(String(50))
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Contact(Base, TimestampMixin):
    __tablename__ = "contacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(255))
    company_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    primary_email: Mapped[str] = mapped_column(String(255), unique=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    contact_type: Mapped[str] = mapped_column(String(50), default="unknown")
    source: Mapped[str] = mapped_column(String(100), default="manual")
    importance_score: Mapped[float] = mapped_column(Float, default=0.5)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class ContactAlias(Base):
    __tablename__ = "contact_aliases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contact_id: Mapped[int] = mapped_column(ForeignKey("contacts.id"), index=True)
    email: Mapped[str] = mapped_column(String(255), index=True)
    display_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source: Mapped[str] = mapped_column(String(100), default="manual")
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ConversationCluster(Base, TimestampMixin):
    __tablename__ = "conversation_clusters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    primary_contact_id: Mapped[int] = mapped_column(ForeignKey("contacts.id"), index=True)
    company_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    cluster_label: Mapped[str] = mapped_column(String(255))
    cluster_type: Mapped[str] = mapped_column(String(50), default="unknown")
    status: Mapped[str] = mapped_column(String(50), default="active")


class Thread(Base, TimestampMixin):
    __tablename__ = "threads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contact_id: Mapped[int] = mapped_column(ForeignKey("contacts.id"), index=True)
    cluster_id: Mapped[int | None] = mapped_column(ForeignKey("conversation_clusters.id"), nullable=True, index=True)
    role_track: Mapped[str] = mapped_column(String(50), default="unknown")
    channel_type: Mapped[str] = mapped_column(String(50), default="email")
    provider_source: Mapped[str] = mapped_column(String(50), default="inkbox")
    external_thread_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    subject: Mapped[str | None] = mapped_column(String(500), nullable=True)
    thread_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_inbound_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_outbound_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    automation_mode: Mapped[str] = mapped_column(String(50), default="autonomous")
    paused_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="active")


class ContactState(Base, TimestampMixin):
    __tablename__ = "contact_states"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contact_id: Mapped[int] = mapped_column(ForeignKey("contacts.id"), index=True)
    cluster_id: Mapped[int | None] = mapped_column(ForeignKey("conversation_clusters.id"), nullable=True, index=True)
    role_track: Mapped[str] = mapped_column(String(50), default="unknown")
    current_stage: Mapped[str] = mapped_column(String(100), default="new")
    current_intent: Mapped[str] = mapped_column(String(100), default="unknown")
    confidence: Mapped[float] = mapped_column(Float, default=0.5)
    risk_level: Mapped[str] = mapped_column(String(50), default="low")
    last_action: Mapped[str | None] = mapped_column(String(255), nullable=True)
    next_recommended_action: Mapped[str | None] = mapped_column(String(255), nullable=True)
    objections_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    open_questions_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    intro_ask_sent: Mapped[bool] = mapped_column(Boolean, default=False)
    hard_pass: Mapped[bool] = mapped_column(Boolean, default=False)
    soft_pass: Mapped[bool] = mapped_column(Boolean, default=False)
    nurture_status: Mapped[str | None] = mapped_column(String(100), nullable=True)
    meeting_status: Mapped[str | None] = mapped_column(String(100), nullable=True)
    dormant_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    thread_id: Mapped[int | None] = mapped_column(ForeignKey("threads.id"), nullable=True, index=True)
    cluster_id: Mapped[int | None] = mapped_column(ForeignKey("conversation_clusters.id"), nullable=True, index=True)
    channel: Mapped[str] = mapped_column(String(50), default="email")
    direction: Mapped[str] = mapped_column(String(50))
    provider_source: Mapped[str] = mapped_column(String(50), default="inkbox")
    external_message_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    subject: Mapped[str | None] = mapped_column(String(500), nullable=True)
    body_text: Mapped[str] = mapped_column(Text, default="")
    body_html: Mapped[str | None] = mapped_column(Text, nullable=True)
    sender_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sender_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    recipient_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    cc_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    bcc_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    attachments_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CallLog(Base):
    __tablename__ = "call_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contact_id: Mapped[int | None] = mapped_column(ForeignKey("contacts.id"), nullable=True, index=True)
    cluster_id: Mapped[int | None] = mapped_column(ForeignKey("conversation_clusters.id"), nullable=True, index=True)
    thread_id: Mapped[int | None] = mapped_column(ForeignKey("threads.id"), nullable=True, index=True)
    role_track: Mapped[str] = mapped_column(String(50), default="unknown")
    external_call_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    outcome: Mapped[str | None] = mapped_column(String(100), nullable=True)
    transcript: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PendingQuestion(Base):
    __tablename__ = "pending_questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contact_id: Mapped[int | None] = mapped_column(ForeignKey("contacts.id"), nullable=True, index=True)
    cluster_id: Mapped[int | None] = mapped_column(ForeignKey("conversation_clusters.id"), nullable=True, index=True)
    thread_id: Mapped[int | None] = mapped_column(ForeignKey("threads.id"), nullable=True, index=True)
    question_type: Mapped[str] = mapped_column(String(100), default="blocked")
    question_text: Mapped[str] = mapped_column(Text)
    context_snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    suggested_options_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(50), default="open")
    user_reply: Mapped[str | None] = mapped_column(Text, nullable=True)
    asked_via: Mapped[str] = mapped_column(String(50), default="telegram")
    external_message_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class KnowledgeEntry(Base):
    __tablename__ = "knowledge_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category: Mapped[str] = mapped_column(String(100))
    key: Mapped[str] = mapped_column(String(255))
    value: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(100), default="system")
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ActionLog(Base):
    __tablename__ = "action_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contact_id: Mapped[int | None] = mapped_column(ForeignKey("contacts.id"), nullable=True, index=True)
    cluster_id: Mapped[int | None] = mapped_column(ForeignKey("conversation_clusters.id"), nullable=True, index=True)
    thread_id: Mapped[int | None] = mapped_column(ForeignKey("threads.id"), nullable=True, index=True)
    action_type: Mapped[str] = mapped_column(String(100), index=True)
    action_payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    result_status: Mapped[str] = mapped_column(String(50), default="ok")
    error_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class NoResponseTask(Base, TimestampMixin):
    __tablename__ = "no_response_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contact_id: Mapped[int] = mapped_column(ForeignKey("contacts.id"), index=True)
    cluster_id: Mapped[int | None] = mapped_column(ForeignKey("conversation_clusters.id"), nullable=True, index=True)
    thread_id: Mapped[int] = mapped_column(ForeignKey("threads.id"), index=True)
    role_track: Mapped[str] = mapped_column(String(50), default="unknown")
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    task_type: Mapped[str] = mapped_column(String(100), default="no_response")
    status: Mapped[str] = mapped_column(String(50), default="due")


class FounderReplyMap(Base):
    __tablename__ = "founder_reply_maps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pending_question_id: Mapped[int] = mapped_column(ForeignKey("pending_questions.id"), index=True)
    inbound_channel: Mapped[str] = mapped_column(String(50), default="telegram")
    inbound_message_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)
    parsed_text: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
