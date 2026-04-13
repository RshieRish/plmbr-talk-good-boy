from backend.app.config import get_settings


class CalendarService:
    def link_for_track(self, role_track: str) -> str:
        settings = get_settings()
        if role_track == "investor":
            return settings.investor_calendar_link
        if role_track == "sales":
            return settings.sales_calendar_link
        return settings.fallback_calendar_link
