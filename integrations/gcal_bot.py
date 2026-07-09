"""Google Calendar integration module for Telegram bot."""
import os
import json
import logging
from datetime import datetime, date, time, timedelta
from pathlib import Path
from typing import Optional, List, Dict

from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    ConversationHandler, CommandHandler, MessageHandler, filters, ContextTypes
)

from integrations.google_calendar import GoogleCalendarClient

logger = logging.getLogger(__name__)

# Conversation states
(AUTH_WAIT_FILE, MENU, SYNC_TOGGLE) = range(3)

TOKEN_FILE = "integrations/token.json"
CREDENTIALS_DIR = Path("integrations")
CREDENTIALS_FILE = CREDENTIALS_DIR / "credentials.json"

T = {
    "btn_auth": "Авторизовать Google",
    "btn_list": "Мои события",
    "btn_sync_on": "Вкл автосинхронизацию",
    "btn_sync_off": "Выкл автосинхронизацию",
    "btn_back": "Назад",
    "auth_instruction": (
        "Для авторизации Google Calendar:\n\n"
        "1. Зайди на https://console.cloud.google.com/apis/credentials\n"
        "2. Создай OAuth 2.0 Client ID (Desktop app)\n"
        "3. Скачай JSON-файл\n"
        "4. Переименуй его в credentials.json\n"
        "5. Отправь файл боту\n\n"
        "Или нажми /skip если сделаешь позже"
    ),
    "auth_ready": "Файл получен! Пробую авторизоваться...",
    "auth_success": "Google Calendar авторизован!",
    "auth_fail": "Ошибка авторизации: {error}",
    "no_auth": "Google не авторизован. Сначала нажми 'Авторизовать Google'",
    "events_title": "Ближайшие события Google Calendar:\n\n",
    "event_row": "{date} - {title}\n",
    "no_events": "Нет ближайших событий",
    "sync_enabled": "Автосинхронизация включена",
    "sync_disabled": "Автосинхронизация выключена",
    "menu_title": "Google Calendar настройки:\n\n"
                  "Автосинхронизация: {sync_status}\n\n"
                  "Что делаем?",
    "sync_on": "Вкл",
    "sync_off": "Выкл",
}


def get_user_setting(telegram_id: int, key: str, default=None):
    """Get user setting from local JSON file."""
    settings_file = Path("integrations") / f"{telegram_id}_gcal.json"
    if settings_file.exists():
        try:
            data = json.loads(settings_file.read_text(encoding="utf-8"))
            return data.get(key, default)
        except Exception:
            pass
    return default


def set_user_setting(telegram_id: int, key: str, value):
    """Set user setting in local JSON file."""
    settings_file = Path("integrations") / f"{telegram_id}_gcal.json"
    settings_file.parent.mkdir(parents=True, exist_ok=True)
    data = {}
    if settings_file.exists():
        try:
            data = json.loads(settings_file.read_text(encoding="utf-8"))
        except Exception:
            pass
    data[key] = value
    settings_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


async def gcal_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show Google Calendar settings menu."""
    telegram_id = update.effective_user.id
    has_auth = TOKEN_FILE.exists()
    sync_enabled = get_user_setting(telegram_id, "sync_enabled", True)

    if not has_auth:
        keyboard = [
            [KeyboardButton(T["btn_auth"])],
            [KeyboardButton(T["btn_back"])],
        ]
        await update.message.reply_text(
            T["no_auth"],
            reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
        )
        return MENU

    sync_status = "Вкл" if sync_enabled else "Выкл"
    keyboard = [
        [KeyboardButton(T["btn_sync_on"]), KeyboardButton(T["btn_sync_off"])],
        [KeyboardButton(T["btn_list"])],
        [KeyboardButton(T["btn_back"])],
    ]
    await update.message.reply_text(
        T["menu_title"].format(sync_status=sync_status),
        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )
    return MENU


async def gcal_auth_wait(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Wait for credentials.json file upload."""
    await update.message.reply_text(T["auth_instruction"])
    return AUTH_WAIT_FILE


async def gcal_auth_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Receive credentials.json file and try to authenticate."""
    document = update.message.document
    if not document:
        await update.message.reply_text("Пожалуйста, отправь файл credentials.json")
        return AUTH_WAIT_FILE

    file = await document.get_file()
    creds_path = CREDENTIALS_DIR / "credentials.json"
    await file.download_to_drive(str(creds_path))
    await update.message.reply_text(T["auth_ready"])

    try:
        from integrations.google_calendar import GoogleCalendarClient
        client = GoogleCalendarClient(
            token_file=str(TOKEN_FILE),
            credentials_file=str(creds_path)
        )
        if client.service:
            await update.message.reply_text(T["auth_success"])
        else:
            await update.message.reply_text(T["auth_fail"].format(error="Service not created"))
    except Exception as e:
        await update.message.reply_text(T["auth_fail"].format(error=str(e)))

    return MENU


async def gcal_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """List upcoming calendar events."""
    if not TOKEN_FILE.exists():
        await update.message.reply_text(T["no_auth"])
        return MENU
    try:
        client = GoogleCalendarClient(
            token_file=str(TOKEN_FILE),
            credentials_file=str(CREDENTIALS_FILE)
        )
        events = client.list_upcoming_events(max_results=10)
        if not events:
            text = T["no_events"]
        else:
            text = T["events_title"]
            for e in events:
                dt = e["start"][:10] if e.get("start") else "?"
                text += T["event_row"].format(date=dt, title=e["summary"])
        await update.message.reply_text(text)
    except Exception as e:
        await update.message.reply_text(f"Ошибка: {e}")
    return MENU


async def gcal_sync_on(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Enable auto-sync."""
    telegram_id = update.effective_user.id
    set_user_setting(telegram_id, "sync_enabled", True)
    await update.message.reply_text(T["sync_enabled"])
    return MENU


async def gcal_sync_off(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Disable auto-sync."""
    telegram_id = update.effective_user.id
    set_user_setting(telegram_id, "sync_enabled", False)
    await update.message.reply_text(T["sync_disabled"])
    return MENU


async def gcal_back(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Return to management menu."""
    keyboard = [
        [KeyboardButton("Цели"), KeyboardButton("Привычки"), KeyboardButton("Категории")],
        [KeyboardButton("Напоминания"), KeyboardButton("Google Календарь"), KeyboardButton("Настройки")],
        [KeyboardButton("Группы")],
        ["\U0001F519 \u041D\u0430\u0437\u0430\u0434"],
    ]
    await update.message.reply_text(
        "\u2699\uFE0F Управление планером:",
        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )
    return ConversationHandler.END


def sync_habit_to_calendar(telegram_id: int, habit_name: str, day: int = None):
    """Auto-sync habit marking to Google Calendar."""
    sync_enabled = get_user_setting(telegram_id, "sync_enabled", True)
    if not sync_enabled:
        return
    if not TOKEN_FILE.exists():
        return
    try:
        client = GoogleCalendarClient(
            token_file=str(TOKEN_FILE),
            credentials_file=str(CREDENTIALS_FILE)
        )
        if not client.service:
            return
        today = date.today()
        if day is not None:
            today = today.replace(day=day)
        start_dt = datetime.combine(today, time(9, 0))
        end_dt = start_dt + timedelta(minutes=15)
        client.create_event(
            summary=f"Привычка: {habit_name}",
            description=f"Отмечена в Planner Pro",
            start_dt=start_dt,
            end_dt=end_dt,
            minutes_before=5
        )
        logger.info(f"Synced habit '{habit_name}' to Google Calendar")
    except Exception as e:
        logger.warning(f"Calendar sync failed: {e}")


def sync_goal_to_calendar(telegram_id: int, goal_name: str,
                           goal_amount: float, deadline_date: date,
                           current_amount: float = 0):
    """Auto-sync goal deadline to Google Calendar."""
    sync_enabled = get_user_setting(telegram_id, "sync_enabled", True)
    if not sync_enabled:
        return
    if not TOKEN_FILE.exists():
        return
    try:
        client = GoogleCalendarClient(
            token_file=str(TOKEN_FILE),
            credentials_file=str(CREDENTIALS_FILE)
        )
        if not client.service:
            return
        client.create_goal_deadline(goal_name, goal_amount, deadline_date, current_amount)
        logger.info(f"Synced goal '{goal_name}' to Google Calendar")
    except Exception as e:
        logger.warning(f"Calendar sync failed: {e}")


gcal_handler = ConversationHandler(
    entry_points=[MessageHandler(filters.Regex("^Google Календарь$"), gcal_menu)],
    states={
        AUTH_WAIT_FILE: [
            MessageHandler(filters.Document.ALL, gcal_auth_file),
            MessageHandler(filters.Regex("/skip"), gcal_menu),
        ],
        MENU: [
            MessageHandler(filters.Regex(f"^{T['btn_auth']}$"), gcal_auth_wait),
            MessageHandler(filters.Regex(f"^{T['btn_list']}$"), gcal_list),
            MessageHandler(filters.Regex(f"^{T['btn_sync_on']}$"), gcal_sync_on),
            MessageHandler(filters.Regex(f"^{T['btn_sync_off']}$"), gcal_sync_off),
            MessageHandler(filters.Regex(f"^{T['btn_back']}$"), gcal_back),
        ],
    },
    fallbacks=[CommandHandler("start", gcal_back)],
    name="gcal_handler",
    persistent=False,
)
