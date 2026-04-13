from dataclasses import dataclass
import json
import os
import re
from typing import Any

import psycopg
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.models import Contact, ContactAlias, ContactState, Thread
from backend.app.services.action_log_service import ActionLogService
from backend.app.services.conversation_cluster_service import ConversationClusterService


PLMBR_CLAIM_BASE_URL = "https://www.plmbr.app/provider/signup"


@dataclass(frozen=True)
class PlmbrProviderRow:
    provider_uuid: str
    business_name: str | None
    email: str | None
    phone: str | None
    claimed_account: bool
    outreach_job_id: str | None = None
    outreach_state: str | None = None
    job_summary: str | None = None
    market: str | None = None
    timezone: str | None = None


class PlmbrReplicationService:
    def __init__(self, db: Session, *, source_database_url: str | None = None):
        self.db = db
        self.source_database_url = source_database_url or os.environ.get("PLMBR_DATABASE_URL")

    def replicate_provider_outreach(self, *, limit: int = 50, include_claimed: bool = True, include_unclaimed: bool = True) -> dict:
        if not self.source_database_url:
            return {"status": "blocked", "reason": "PLMBR_DATABASE_URL is not configured.", "imported": 0}
        rows = self._fetch_provider_outreach(limit=limit, include_claimed=include_claimed, include_unclaimed=include_unclaimed)
        return self.replicate_rows(rows)

    def replicate_rows(self, rows: list[PlmbrProviderRow]) -> dict:
        imported = 0
        claimed = 0
        unclaimed = 0
        contact_ids: list[int] = []
        for row in rows:
            contact, thread, state = self._upsert_provider(row)
            imported += 1
            if row.claimed_account:
                claimed += 1
            else:
                unclaimed += 1
            contact_ids.append(contact.id)
            ActionLogService(self.db).log(
                "plmbr_provider_replicated",
                contact_id=contact.id,
                cluster_id=thread.cluster_id,
                thread_id=thread.id,
                payload={
                    "provider_uuid": row.provider_uuid,
                    "outreach_job_id": row.outreach_job_id,
                    "claimed_account": row.claimed_account,
                    "outreach_state": row.outreach_state,
                    "state_id": state.id,
                },
            )
        return {
            "status": "ok",
            "imported": imported,
            "claimed": claimed,
            "unclaimed": unclaimed,
            "contact_ids": contact_ids,
        }

    def _fetch_provider_outreach(self, *, limit: int, include_claimed: bool, include_unclaimed: bool) -> list[PlmbrProviderRow]:
        limit = max(1, min(int(limit), 250))
        include_filter = self._claimed_filter(include_claimed=include_claimed, include_unclaimed=include_unclaimed)
        query = f"""
            select
                c.uuid::text as provider_uuid,
                c.businessname,
                coalesce(o.provider_email_snapshot, u.email, c.emails) as email,
                coalesce(o.provider_phone_e164, c.primaryphone) as phone,
                coalesce(o.claimed_account_snapshot, c.claimed, u.id is not null, false) as claimed_account,
                o.id::text as outreach_job_id,
                o.state as outreach_state,
                o.high_level_job_summary,
                o.market,
                o.timezone
            from public.provider_outreach_jobs o
            join public.companyinfo c on c.uuid = o.provider_uuid
            left join public.users u on u.provider_id = c.uuid and u.role = 'provider'
            where {include_filter}
            order by o.updated_at desc nulls last, o.created_at desc nulls last, o.id
            limit %s
        """
        with psycopg.connect(self.source_database_url) as conn:
            conn.execute("BEGIN READ ONLY")
            with conn.cursor() as cur:
                cur.execute(query, (limit,))
                rows = [
                    PlmbrProviderRow(
                        provider_uuid=str(provider_uuid),
                        business_name=business_name,
                        email=_first_email(email),
                        phone=_normalize_phone(phone),
                        claimed_account=bool(claimed_account),
                        outreach_job_id=str(outreach_job_id) if outreach_job_id else None,
                        outreach_state=outreach_state,
                        job_summary=job_summary,
                        market=market,
                        timezone=timezone,
                    )
                    for (
                        provider_uuid,
                        business_name,
                        email,
                        phone,
                        claimed_account,
                        outreach_job_id,
                        outreach_state,
                        job_summary,
                        market,
                        timezone,
                    ) in cur.fetchall()
                ]
            conn.rollback()
        return rows

    def _claimed_filter(self, *, include_claimed: bool, include_unclaimed: bool) -> str:
        if include_claimed and include_unclaimed:
            return "true"
        if include_claimed:
            return "coalesce(o.claimed_account_snapshot, c.claimed, false) is true"
        if include_unclaimed:
            return "coalesce(o.claimed_account_snapshot, c.claimed, false) is false"
        return "false"

    def _upsert_provider(self, row: PlmbrProviderRow) -> tuple[Contact, Thread, ContactState]:
        email = _first_email(row.email) or f"plmbr-provider-{row.provider_uuid}@plmbr.local"
        phone = _normalize_phone(row.phone)
        contact = self.db.query(Contact).filter(func.lower(Contact.primary_email) == email.lower()).first()
        if contact is None:
            contact = Contact(
                full_name=row.business_name or f"PLMBR Provider {row.provider_uuid[:8]}",
                company_name=row.business_name,
                primary_email=email,
                phone=phone,
                contact_type="sales",
                source="plmbr_replica",
                importance_score=0.7,
            )
        contact.full_name = row.business_name or contact.full_name
        contact.company_name = row.business_name or contact.company_name
        contact.phone = phone or contact.phone
        contact.contact_type = "sales"
        contact.source = "plmbr_replica"
        contact.notes = json.dumps(_provider_notes(row), sort_keys=True)
        self.db.add(contact)
        self.db.commit()
        self.db.refresh(contact)

        alias = self.db.query(ContactAlias).filter(func.lower(ContactAlias.email) == email.lower()).first()
        if alias is None:
            alias = ContactAlias(contact_id=contact.id, email=email, display_name=contact.full_name, source="plmbr_replica")
            self.db.add(alias)
            self.db.commit()

        cluster = ConversationClusterService(self.db).get_or_create_for_contact(contact, role_track="sales")
        thread = self.db.query(Thread).filter(Thread.external_thread_id == f"plmbr-provider-{row.provider_uuid}").first()
        if thread is None:
            thread = Thread(
                contact_id=contact.id,
                cluster_id=cluster.id,
                role_track="sales",
                channel_type="email",
                provider_source="plmbr",
                external_thread_id=f"plmbr-provider-{row.provider_uuid}",
                subject=_provider_subject(row),
                status="active",
            )
        thread.contact_id = contact.id
        thread.cluster_id = cluster.id
        thread.role_track = "sales"
        thread.provider_source = "plmbr"
        thread.subject = _provider_subject(row)
        thread.thread_summary = _provider_summary(row)
        self.db.add(thread)
        self.db.commit()
        self.db.refresh(thread)

        state = (
            self.db.query(ContactState)
            .filter(ContactState.contact_id == contact.id, ContactState.role_track == "sales")
            .order_by(ContactState.updated_at.desc())
            .first()
        )
        if state is None:
            state = ContactState(contact_id=contact.id, cluster_id=cluster.id, role_track="sales")
        state.cluster_id = cluster.id
        state.current_stage = "provider_claimed" if row.claimed_account else "provider_unclaimed"
        state.current_intent = "sales_update" if row.claimed_account else "claim_account"
        state.confidence = 0.9
        state.risk_level = "low"
        state.nurture_status = "plmbr_claimed" if row.claimed_account else "plmbr_unclaimed"
        state.next_recommended_action = "send_general_sales_update" if row.claimed_account else _claim_link(row.provider_uuid)
        self.db.add(state)
        self.db.commit()
        self.db.refresh(state)
        return contact, thread, state


def _provider_subject(row: PlmbrProviderRow) -> str:
    return "PLMBR provider sales update" if row.claimed_account else "PLMBR provider claim account"


def _provider_summary(row: PlmbrProviderRow) -> str:
    claim_state = "claimed" if row.claimed_account else "claim required"
    parts = [f"PLMBR provider {claim_state}."]
    if row.outreach_state:
        parts.append(f"Outreach state: {row.outreach_state}.")
    if row.job_summary:
        parts.append(f"Job context: {row.job_summary}")
    return " ".join(parts)


def _provider_notes(row: PlmbrProviderRow) -> dict[str, Any]:
    return {
        "source": "plmbr",
        "provider_uuid": row.provider_uuid,
        "outreach_job_id": row.outreach_job_id,
        "claimed_account": row.claimed_account,
        "outreach_state": row.outreach_state,
        "job_summary": row.job_summary,
        "claim_link": _claim_link(row.provider_uuid),
        "market": row.market,
        "timezone": row.timezone,
    }


def _claim_link(provider_uuid: str) -> str:
    return f"{PLMBR_CLAIM_BASE_URL}?claim={provider_uuid}"


def _first_email(value: str | None) -> str | None:
    if not value:
        return None
    match = re.search(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", str(value), re.IGNORECASE)
    return match.group(0).strip().lower() if match else None


def _normalize_phone(value: str | None) -> str | None:
    if not value:
        return None
    text = str(value).strip()
    if text.startswith("+"):
        return text
    digits = "".join(ch for ch in text if ch.isdigit())
    if len(digits) == 10:
        return f"+1{digits}"
    if len(digits) == 11 and digits.startswith("1"):
        return f"+{digits}"
    return text or None
