from dataclasses import dataclass
import re

from sqlalchemy.orm import Session

from backend.app.models import Contact, Thread
from backend.app.services.action_log_service import ActionLogService
from backend.app.services.calendar_service import CalendarService
from backend.app.services.contact_resolution_service import ContactResolutionService
from backend.app.services.conversation_cluster_service import ConversationClusterService
from backend.app.services.founder_summary_service import FounderSummaryService
from backend.app.services.investor_policy_service import InvestorPolicyService
from backend.app.services.sales_policy_service import SalesPolicyService
from backend.app.services.telegram_service import TelegramService
from backend.app.tools.action_tools import ActionTools


@dataclass
class TelegramCommand:
    command: str
    target: str | None = None
    message: str | None = None


class TelegramCommandService:
    def __init__(self, db: Session):
        self.db = db

    def parse(self, text: str) -> TelegramCommand:
        clean = text.strip()
        lower = clean.lower()
        if lower == "update me":
            return TelegramCommand("summary")
        if lower == "daily summary":
            return TelegramCommand("summary")
        if lower == "what needs me":
            return TelegramCommand("needs_attention")
        patterns = [
            (r"^status on (.+)$", "status"),
            (r"^email (.+) the deck$", "email_deck"),
            (r"^email ([^:]+):\s*(.+)$", "email_custom"),
            (r"^follow up with (.+)$", "follow_up"),
            (r"^pause (.+)$", "pause"),
            (r"^resume (.+)$", "resume"),
            (r"^send calendar link to (.+)$", "send_calendar_link"),
            (r"^call (.+)$", "call"),
        ]
        for pattern, command in patterns:
            match = re.match(pattern, clean, flags=re.IGNORECASE)
            if match:
                if command == "email_custom":
                    return TelegramCommand(command, match.group(1).strip(), match.group(2).strip())
                return TelegramCommand(command, match.group(1).strip())
        return TelegramCommand("unknown", message=clean)

    def execute(self, text: str) -> dict:
        parsed = self.parse(text)
        summaries = FounderSummaryService(self.db)
        if parsed.command == "summary":
            confirmation = summaries.update_me()
            TelegramService(self.db).send_confirmation(confirmation)
            return self._finish(parsed, "summary", confirmation)
        if parsed.command == "needs_attention":
            confirmation = summaries.needs_attention()
            TelegramService(self.db).send_confirmation(confirmation)
            return self._finish(parsed, "needs_attention", confirmation)
        if parsed.command == "unknown" or parsed.target is None:
            confirmation = f"I could not parse that command: {text}"
            TelegramService(self.db).send_confirmation(confirmation)
            return self._finish(parsed, "unrecognized", confirmation, status="error")

        contact = ContactResolutionService(self.db).resolve_by_name(parsed.target)
        if contact is None:
            confirmation = f"I could not resolve {parsed.target}."
            TelegramService(self.db).send_confirmation(confirmation)
            return self._finish(parsed, "unresolved", confirmation, status="error")

        thread = self._thread_for(contact)
        if parsed.command == "status":
            confirmation = summaries.status_on(contact)
            TelegramService(self.db).send_confirmation(confirmation)
            return self._finish(parsed, "status", confirmation, contact, thread)
        if parsed.command == "email_deck":
            result = self._policy(contact, thread).send_custom_email(
                contact,
                thread,
                subject="Inkbox deck",
                body=f"Hi {contact.full_name.split()[0]}, sending over the Inkbox deck.",
                action_type="founder_command_email_deck",
            )
            confirmation = f"Sent the deck to {contact.full_name}."
            TelegramService(self.db).send_confirmation(confirmation)
            return self._finish(parsed, result["status"], confirmation, contact, thread)
        if parsed.command == "email_custom":
            result = self._policy(contact, thread).send_custom_email(
                contact,
                thread,
                subject="Inkbox",
                body=parsed.message or "",
                action_type="founder_command_email_custom",
            )
            confirmation = f"Sent your note to {contact.full_name}."
            TelegramService(self.db).send_confirmation(confirmation)
            return self._finish(parsed, result["status"], confirmation, contact, thread)
        if parsed.command == "follow_up":
            result = self._policy(contact, thread).send_followup(contact, thread, reason="founder_command")
            confirmation = f"Followed up with {contact.full_name}."
            TelegramService(self.db).send_confirmation(confirmation)
            return self._finish(parsed, result["status"], confirmation, contact, thread)
        if parsed.command == "pause":
            thread.status = "paused"
            thread.paused_reason = "founder_command"
            self.db.add(thread)
            self.db.commit()
            confirmation = f"Paused {contact.full_name}."
            TelegramService(self.db).send_confirmation(confirmation)
            return self._finish(parsed, "paused", confirmation, contact, thread)
        if parsed.command == "resume":
            thread.status = "active"
            thread.paused_reason = None
            self.db.add(thread)
            self.db.commit()
            confirmation = f"Resumed {contact.full_name}."
            TelegramService(self.db).send_confirmation(confirmation)
            return self._finish(parsed, "resumed", confirmation, contact, thread)
        if parsed.command == "send_calendar_link":
            link = CalendarService().link_for_track(thread.role_track)
            result = self._policy(contact, thread).send_custom_email(
                contact,
                thread,
                subject="Inkbox calendar link",
                body=f"Hi {contact.full_name.split()[0]}, here is the calendar link: {link}",
                action_type="founder_command_calendar_link",
            )
            confirmation = f"Sent a calendar link to {contact.full_name}."
            TelegramService(self.db).send_confirmation(confirmation)
            return self._finish(parsed, result["status"], confirmation, contact, thread)
        if parsed.command == "call":
            ActionTools(self.db).place_call(contact, thread, reason="founder_command")
            confirmation = f"Queued a call to {contact.full_name}."
            TelegramService(self.db).send_confirmation(confirmation)
            return self._finish(parsed, "call_scheduled", confirmation, contact, thread)
        confirmation = f"Command {parsed.command} is not supported yet."
        TelegramService(self.db).send_confirmation(confirmation)
        return self._finish(parsed, "unsupported", confirmation, contact, thread, status="error")

    def _policy(self, contact: Contact, thread: Thread):
        if thread.role_track == "sales" or contact.contact_type == "sales":
            return SalesPolicyService(self.db)
        return InvestorPolicyService(self.db)

    def _thread_for(self, contact: Contact) -> Thread:
        thread = (
            self.db.query(Thread)
            .filter(Thread.contact_id == contact.id)
            .order_by(Thread.updated_at.desc())
            .first()
        )
        if thread:
            return thread
        cluster = ConversationClusterService(self.db).get_or_create_for_contact(contact, role_track=contact.contact_type)
        thread = Thread(
            contact_id=contact.id,
            cluster_id=cluster.id,
            role_track=contact.contact_type,
            channel_type="email",
            provider_source="inkbox",
            subject="Founder command",
            status="active",
        )
        self.db.add(thread)
        self.db.commit()
        self.db.refresh(thread)
        return thread

    def _finish(
        self,
        parsed: TelegramCommand,
        result_status: str,
        confirmation: str,
        contact: Contact | None = None,
        thread: Thread | None = None,
        *,
        status: str = "ok",
    ) -> dict:
        ActionLogService(self.db).log(
            "telegram_command",
            contact_id=contact.id if contact else None,
            cluster_id=thread.cluster_id if thread else None,
            thread_id=thread.id if thread else None,
            payload={"command": parsed.command, "target": parsed.target, "message": parsed.message},
            status=status,
        )
        return {"status": result_status, "confirmation": confirmation, "command": parsed.command}
