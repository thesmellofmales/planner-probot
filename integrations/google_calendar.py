"""Google Calendar integration for Planner Pro reminders."""
import os
import json
import logging
from datetime import datetime, timedelta, date, time
from pathlib import Path
from typing import Optional, List, Dict

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/calendar.events"]
TOKEN_FILE = "integrations/token.json"
CREDENTIALS_FILE = "integrations/credentials.json"


class GoogleCalendarClient:
    def __init__(self, token_file: str = TOKEN_FILE,
                 credentials_file: str = CREDENTIALS_FILE):
        self.token_file = Path(token_file)
        self.credentials_file = Path(credentials_file)
        self.service = None
        self._authenticate()

    def _authenticate(self):
        creds = None
        if self.token_file.exists():
            try:
                creds = Credentials.from_authorized_user_file(
                    str(self.token_file), SCOPES)
            except Exception as e:
                logger.warning(f"Token load error: {e}")

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not self.credentials_file.exists():
                    logger.error(
                        "Google Calendar credentials not found.\n"
                        "1. Go to https://console.cloud.google.com/apis/credentials\n"
                        "2. Create OAuth 2.0 Client ID (Desktop app)\n"
                        "3. Download JSON as integrations/credentials.json"
                    )
                    return
                flow = InstalledAppFlow.from_client_secrets_file(
                    str(self.credentials_file), SCOPES)
                creds = flow.run_local_server(port=0)

            self.token_file.parent.mkdir(parents=True, exist_ok=True)
            self.token_file.write_text(creds.to_json(), encoding="utf-8")

        self.service = build("calendar", "v3", credentials=creds)
        logger.info("Google Calendar authenticated")

    def create_event(self, summary: str, description: str = "",
                     start_dt: Optional[datetime] = None,
                     end_dt: Optional[datetime] = None,
                     minutes_before: int = 15) -> Optional[Dict]:
        if not self.service:
            logger.error("Calendar not authenticated")
            return None

        if start_dt is None:
            start_dt = datetime.now()
        if end_dt is None:
            end_dt = start_dt + timedelta(minutes=30)

        event = {
            "summary": summary,
            "description": description,
            "start": {
                "dateTime": start_dt.isoformat(),
                "timeZone": "Europe/Moscow",
            },
            "end": {
                "dateTime": end_dt.isoformat(),
                "timeZone": "Europe/Moscow",
            },
            "reminders": {
                "useDefault": False,
                "overrides": [
                    {"method": "popup", "minutes": minutes_before},
                    {"method": "email", "minutes": minutes_before * 2},
                ],
            },
        }

        try:
            result = self.service.events().insert(
                calendarId="primary", body=event).execute()
            logger.info(f"Event created: {result.get('htmlLink')}")
            return {
                "id": result.get("id"),
                "link": result.get("htmlLink"),
                "summary": summary,
                "start": start_dt.isoformat(),
            }
        except HttpError as e:
            logger.error(f"Calendar API error: {e}")
            return None

    def create_daily_habit_reminder(self, habit_name: str,
                                    reminder_time: time = time(9, 0),
                                    days_ahead: int = 30) -> Optional[Dict]:
        start_dt = datetime.combine(date.today(), reminder_time)
        if start_dt < datetime.now():
            start_dt += timedelta(days=1)
        end_dt = start_dt + timedelta(minutes=15)
        summary = f"Привычка: {habit_name}"
        description = f"Не забудь отметить привычку: {habit_name}"
        return self.create_event(summary, description, start_dt, end_dt,
                                 minutes_before=5)

    def create_goal_deadline(self, goal_name: str, goal_amount: float,
                             deadline_date: date,
                             current_amount: float = 0) -> Optional[Dict]:
        remaining = goal_amount - current_amount
        start_dt = datetime.combine(deadline_date, time(10, 0))
        end_dt = start_dt + timedelta(hours=1)
        summary = f"Дедлайн: {goal_name}"
        description = (
            f"Цель: {goal_name}\n"
            f"Сумма: {current_amount:.0f} / {goal_amount:.0f}\n"
            f"Осталось: {remaining:.0f}"
        )
        return self.create_event(summary, description, start_dt, end_dt,
                                 minutes_before=1440)

    def create_mood_reminder(self, reminder_time: time = time(20, 0)) -> Optional[Dict]:
        start_dt = datetime.combine(date.today(), reminder_time)
        if start_dt < datetime.now():
            start_dt += timedelta(days=1)
        end_dt = start_dt + timedelta(minutes=15)
        summary = "Оцени настроение"
        description = "Как прошёл твой день? Оцени настроение от 1 до 10!"
        return self.create_event(summary, description, start_dt, end_dt,
                                 minutes_before=5)

    def create_weekly_review(self, weekday: int = 0,
                             review_time: time = time(19, 0)) -> Optional[Dict]:
        today = date.today()
        days_ahead = (weekday - today.weekday()) % 7
        if days_ahead == 0:
            days_ahead = 7
        start_dt = datetime.combine(
            today + timedelta(days=days_ahead), review_time)
        end_dt = start_dt + timedelta(hours=1)
        summary = "Еженедельный обзор планера"
        description = "Проверь прогресс за неделю. Какие привычки выполнены? Как баланс?"
        return self.create_event(summary, description, start_dt, end_dt,
                                 minutes_before=30)

    def list_upcoming_events(self, max_results: int = 10) -> List[Dict]:
        if not self.service:
            return []
        try:
            now = datetime.utcnow().isoformat() + "Z"
            events = self.service.events().list(
                calendarId="primary", timeMin=now,
                maxResults=max_results, singleEvents=True,
                orderBy="startTime"
            ).execute()
            result = []
            for event in events.get("items", []):
                start = event["start"].get("dateTime", event["start"].get("date"))
                result.append({
                    "id": event.get("id"),
                    "summary": event.get("summary"),
                    "start": start,
                    "link": event.get("htmlLink"),
                })
            return result
        except HttpError as e:
            logger.error(f"List error: {e}")
            return []

    def delete_event(self, event_id: str) -> bool:
        if not self.service:
            return False
        try:
            self.service.events().delete(
                calendarId="primary", eventId=event_id).execute()
            logger.info(f"Event deleted: {event_id}")
            return True
        except HttpError as e:
            logger.error(f"Delete error: {e}")
            return False
