"""Scheduler for push notifications via Telegram bot."""
import asyncio
import logging
from datetime import datetime, time, timedelta
from typing import Optional

from telegram import Bot
from telegram.error import TelegramError

from db.session import get_session
from db.models import User, DailyQuest, HabitDay, MoodRecord, Reminder, PlannerSettings

logger = logging.getLogger(__name__)


class NotificationScheduler:
    def __init__(self, bot_token: str):
        self.bot = Bot(token=bot_token)
        self._tasks = []

    async def _send_message(self, telegram_id: int, text: str):
        try:
            await self.bot.send_message(chat_id=telegram_id, text=text)
        except TelegramError as e:
            logger.error(f"Send to {telegram_id} failed: {e}")

    async def notify_unfinished_habits(self):
        session = get_session()
        try:
            today = datetime.now().day
            users = session.query(User).all()
            for user in users:
                habits = session.query(HabitDay).filter_by(
                    user_id=user.id, day=today,
                    month=datetime.now().month, year=datetime.now().year
                ).all()
                total = len(habits)
                done = sum(1 for h in habits if h.marked)
                if total > 0 and done < total:
                    await self._send_message(
                        user.telegram_id,
                        f"Napominanie: vypolneno {done}/{total} privychek na segodnya!\n"
                        f"Ostalos: {total - done}"
                    )
        finally:
            session.close()

    async def notify_mood_reminder(self):
        session = get_session()
        try:
            today = datetime.now().date()
            users = session.query(User).all()
            for user in users:
                mood = session.query(MoodRecord).filter_by(
                    user_id=user.id, date=today
                ).first()
                if not mood:
                    await self._send_message(
                        user.telegram_id,
                        "Kak proshyol tvoy den? Oceni nastroenie!"
                    )
        finally:
            session.close()

    async def notify_quests_available(self):
        session = get_session()
        try:
            today = datetime.now().date()
            users = session.query(User).all()
            for user in users:
                quests = session.query(DailyQuest).filter_by(
                    user_id=user.id, date=today, completed=False
                ).count()
                if quests > 0:
                    await self._send_message(
                        user.telegram_id,
                        f"Ezhednevnye kvesty: {quests} aktivny! Vypolnyay i poluchay XP!"
                    )
        finally:
            session.close()

    async def process_custom_reminders(self):
        session = get_session()
        try:
            now = datetime.now()
            reminders = session.query(Reminder).filter_by(enabled=True).all()
            for r in reminders:
                user = session.query(User).filter_by(id=r.user_id).first()
                if not user:
                    continue

                settings = session.query(PlannerSettings).filter_by(
                    user_id=r.user_id).first()
                if settings and not settings.reminder_enabled:
                    continue

                should_fire = False
                if r.schedule_type == "fixed" and r.fixed_time:
                    parts = r.fixed_time.split(":")
                    if len(parts) == 2:
                        h, m = int(parts[0]), int(parts[1])
                        if now.hour == h and now.minute == m:
                            should_fire = True
                elif r.schedule_type == "interval" and r.interval_minutes:
                    if r.last_fired is None:
                        should_fire = True
                    else:
                        elapsed = (now - r.last_fired).total_seconds() / 60
                        if elapsed >= r.interval_minutes:
                            should_fire = True
                elif r.schedule_type == "deadline" and r.deadline_days_before:
                    pass

                if should_fire:
                    await self._send_message(
                        user.telegram_id,
                        f"{r.title}\n\n{r.message}" if r.message else r.title
                    )
                    r.last_fired = now
                    session.commit()
        finally:
            session.close()

    async def schedule_daily(self):
        while True:
            now = datetime.now()
            morning = time(9, 0)
            evening = time(20, 0)
            if now.hour == morning.hour and now.minute == morning.minute:
                await self.notify_unfinished_habits()
                await self.notify_quests_available()
            elif now.hour == evening.hour and now.minute == evening.minute:
                await self.notify_mood_reminder()
            await self.process_custom_reminders()
            await asyncio.sleep(60)

    async def start(self):
        logger.info("Notification scheduler started")
        self._tasks.append(asyncio.create_task(self.schedule_daily()))

    async def stop(self):
        for task in self._tasks:
            task.cancel()
        logger.info("Notification scheduler stopped")
