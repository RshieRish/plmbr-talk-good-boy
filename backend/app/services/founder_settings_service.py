from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.models import UserConfig


def founder_email_for_cc(db: Session) -> str:
    row = db.query(UserConfig).order_by(UserConfig.id.asc()).first()
    configured = (row.email if row else None) or ""
    settings_email = get_settings().founder_email
    if _is_real_email(configured):
        return configured
    return settings_email or configured


def _is_real_email(value: str | None) -> bool:
    email = (value or "").strip().lower()
    return bool(email and "@" in email and not email.endswith(".local"))
