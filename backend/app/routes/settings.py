from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.db import get_db
from backend.app.models import UserConfig
from backend.app.schemas import SettingsRequest

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
def get_settings_row(db: Session = Depends(get_db)) -> dict:
    return _settings_dict(_get_or_create(db))


@router.post("")
def update_settings(payload: SettingsRequest, db: Session = Depends(get_db)) -> dict:
    row = _get_or_create(db)
    for key, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(row, key, value)
    db.add(row)
    db.commit()
    db.refresh(row)
    return _settings_dict(row)


def _get_or_create(db: Session) -> UserConfig:
    row = db.query(UserConfig).first()
    if row:
        return row
    row = UserConfig()
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _settings_dict(row: UserConfig) -> dict:
    return {
        "id": row.id,
        "full_name": row.full_name,
        "email": row.email,
        "timezone": row.timezone,
        "telegram_chat_id": row.telegram_chat_id,
        "default_autonomy_mode": row.default_autonomy_mode,
        "investor_calendar_link": row.investor_calendar_link,
        "sales_calendar_link": row.sales_calendar_link,
        "fallback_calendar_link": row.fallback_calendar_link,
        "work_hours_start": row.work_hours_start,
        "work_hours_end": row.work_hours_end,
        "quiet_hours_enabled": row.quiet_hours_enabled,
        "emergency_stop_enabled": row.emergency_stop_enabled,
    }
