"""
Wrapper autour de Google Calendar API — utilisé uniquement par le Palier 3.
Nécessite un compte de service Google avec accès partagé au calendrier du client
(google_calendar_id stocké sur le Client).
"""
import logging
from datetime import datetime, timedelta

from google.oauth2 import service_account
from googleapiclient.discovery import build

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

_SCOPES = ["https://www.googleapis.com/auth/calendar"]


def _get_service():
    credentials = service_account.Credentials.from_service_account_file(
        settings.GOOGLE_CALENDAR_CREDENTIALS_JSON, scopes=_SCOPES
    )
    return build("calendar", "v3", credentials=credentials)


def get_available_slots(
    calendar_id: str, duration_minutes: int = 30, days_ahead: int = 5, working_hours: tuple[int, int] = (8, 17)
) -> list[datetime]:
    """
    Renvoie une liste de créneaux libres (heure de début) sur les `days_ahead`
    prochains jours ouvrés, en excluant les événements déjà présents au calendrier.
    """
    service = _get_service()
    now = datetime.utcnow()
    time_min = now.isoformat() + "Z"
    time_max = (now + timedelta(days=days_ahead)).isoformat() + "Z"

    events_result = service.events().list(
        calendarId=calendar_id, timeMin=time_min, timeMax=time_max, singleEvents=True, orderBy="startTime"
    ).execute()
    busy_ranges = [
        (
            datetime.fromisoformat(e["start"]["dateTime"]),
            datetime.fromisoformat(e["end"]["dateTime"]),
        )
        for e in events_result.get("items", [])
        if "dateTime" in e.get("start", {})
    ]

    slots: list[datetime] = []
    day_cursor = now.replace(hour=working_hours[0], minute=0, second=0, microsecond=0)
    while len(slots) < 6 and day_cursor < now + timedelta(days=days_ahead):
        if day_cursor.weekday() < 5 and working_hours[0] <= day_cursor.hour < working_hours[1]:
            slot_end = day_cursor + timedelta(minutes=duration_minutes)
            overlap = any(day_cursor < b_end and slot_end > b_start for b_start, b_end in busy_ranges)
            if not overlap and day_cursor > now:
                slots.append(day_cursor)
        day_cursor += timedelta(minutes=duration_minutes)
        if day_cursor.hour >= working_hours[1]:
            day_cursor = (day_cursor + timedelta(days=1)).replace(hour=working_hours[0], minute=0)

    return slots


def book_slot(calendar_id: str, start_time: datetime, duration_minutes: int, summary: str, description: str = "") -> str:
    """Crée l'événement dans Google Calendar et retourne son id."""
    service = _get_service()
    end_time = start_time + timedelta(minutes=duration_minutes)
    event = {
        "summary": summary,
        "description": description,
        "start": {"dateTime": start_time.isoformat(), "timeZone": "Indian/Antananarivo"},
        "end": {"dateTime": end_time.isoformat(), "timeZone": "Indian/Antananarivo"},
    }
    created = service.events().insert(calendarId=calendar_id, body=event).execute()
    return created["id"]
