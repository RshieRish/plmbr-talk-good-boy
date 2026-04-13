from dataclasses import dataclass
import re


@dataclass
class Decision:
    contact_type: str
    role_track: str
    stage: str
    intent: str
    confidence: float
    risk_level: str
    needs_user_input: bool
    recommended_action: str
    rationale: str
    data_needed: list[str]
    message_goal: str


class ClassificationService:
    def classify(self, *, email: str, subject: str | None, body_text: str, fallback_track: str = "unknown") -> Decision:
        text = f"{subject or ''} {body_text}".lower()
        domain = email.lower().split("@")[-1]
        role_track = fallback_track
        if role_track == "unknown":
            investor_signal = re.search(r"\b(invest|investment|investor|investing|fundraise|fundraising)\b", text)
            if (
                domain.endswith(".vc")
                or "capital" in domain
                or "fund" in domain
                or investor_signal
            ):
                role_track = "investor"
            elif "clinic" in domain or "provider" in domain or "health" in domain:
                role_track = "sales"
        hard_pass = any(marker in text for marker in ["hard pass", "not a fit", "not interested", "no thanks"])
        soft_pass = "pass for now" in text and not hard_pass
        if hard_pass:
            return Decision(role_track, role_track, "closed", "hard_pass", 0.92, "high", False, "one_time_intro_ask", "Hard-pass language detected.", [], "Gracefully ask for one intro.")
        if soft_pass:
            return Decision(role_track, role_track, "nurture", "soft_pass", 0.78, "medium", False, "nurture", "Soft pass language detected.", [], "Stay warm without intro ask.")
        if "deck" in text:
            return Decision(role_track, role_track, "engaged", "deck_request", 0.76, "low", False, "send_deck", "Deck continuity detected.", [], "Send or reference the deck.")
        if "meet" in text or "calendar" in text or "demo" in text:
            return Decision(role_track, role_track, "meeting", "meeting_interest", 0.82, "low", False, "send_calendar", "Meeting intent detected.", [], "Move toward a meeting.")
        return Decision(role_track, role_track, "open", "unknown", 0.55, "low", False, "follow_up", "Default classification.", [], "Keep the conversation moving.")
