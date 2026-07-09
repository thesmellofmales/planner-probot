"""Planner settings CRUD via Telegram bot."""
import logging
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    ConversationHandler, CommandHandler, MessageHandler, filters
)

logger = logging.getLogger(__name__)

(SEL, EDIT_VAL) = range(2)

T = {
    "title": "Настройки планера:\n\n",
    "back": "Назад",
    "done": "Готово",
    "saved": "Сохранено!",
}


def get_user_id(telegram_id):
    from db.session import get_session
    from db.models import User
    session = get_session()
    try:
        user = session.query(User).filter_by(telegram_id=telegram_id).first()
        return user.id if user else None
    finally:
        session.close()


def get_or_create_settings(user_db_id):
    from db.session import get_session
    from db.models import PlannerSettings
    session = get_session()
    try:
        s = session.query(PlannerSettings).filter_by(user_id=user_db_id).first()
        if not s:
            s = PlannerSettings(user_id=user_db_id)
            session.add(s)
            session.commit()
        return s
    finally:
        session.close()


async def settings_menu(update, context):
    user_id = get_user_id(update.effective_user.id)
    if not user_id:
        await update.message.reply_text("Сначала /start")
        return ConversationHandler.END
    s = get_or_create_settings(user_id)
    context.user_data["settings"] = s
    text = T["title"]
    text += f"Валюта: {s.currency or 'руб'}\n"
    text += f"Название: {s.planner_name or 'Планер'}\n"
    text += f"Часовой пояс: {s.timezone or 'Europe/Moscow'}\n"
    text += f"Утро: {s.morning_reminder_time or '09:00'}\n"
    text += f"Вечер: {s.evening_reminder_time or '20:00'}\n"
    text += f"Напоминания: {'вкл' if s.reminder_enabled else 'выкл'}\n\n"
    text += "Что изменить?"
    keyboard = [
        [KeyboardButton("Валюту"), KeyboardButton("Название")],
        [KeyboardButton("Часовой пояс")],
        [KeyboardButton("Утро"), KeyboardButton("Вечер")],
        [KeyboardButton("Напоминания вкл/выкл")],
        [KeyboardButton(T["done"])],
    ]
    await update.message.reply_text(
        text, reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )
    return SEL


async def settings_select(update, context):
    text = update.message.text
    if text == T["done"]:
        await update.message.reply_text(T["saved"])
        return ConversationHandler.END
    field_map = {
        "Валюту": "currency",
        "Название": "planner_name",
        "Часовой пояс": "timezone",
        "Утро": "morning_reminder_time",
        "Вечер": "evening_reminder_time",
        "Напоминания вкл/выкл": "reminder_enabled",
    }
    field = field_map.get(text)
    if not field:
        return ConversationHandler.END
    context.user_data["edit_field"] = field
    if field == "reminder_enabled":
        s = context.user_data.get("settings")
        from db.session import get_session
        session = get_session()
        try:
            s2 = session.merge(s)
            s2.reminder_enabled = not s2.reminder_enabled
            session.commit()
            await update.message.reply_text(
                f"Напоминания {'включены' if s2.reminder_enabled else 'выключены'}"
            )
        finally:
            session.close()
        await settings_menu(update, context)
        return SEL
    prompts = {
        "currency": "Введи символ валюты (например, руб, $, EUR):",
        "planner_name": "Введи название планера:",
        "timezone": "Введи часовой пояс (например, Europe/Moscow, Asia/Yekaterinburg):",
        "morning_reminder_time": "Время утреннего напоминания (ЧЧ:ММ):",
        "evening_reminder_time": "Время вечернего напоминания (ЧЧ:ММ):",
    }
    await update.message.reply_text(prompts.get(field, "Введи значение:"))
    return EDIT_VAL


async def settings_value(update, context):
    text = update.message.text
    if text == T["back"]:
        return ConversationHandler.END
    field = context.user_data["edit_field"]
    s = context.user_data.get("settings")
    from db.session import get_session
    session = get_session()
    try:
        s2 = session.merge(s)
        setattr(s2, field, text)
        session.commit()
        await update.message.reply_text(T["saved"])
    finally:
        session.close()
    return ConversationHandler.END


settings_handler = ConversationHandler(
    entry_points=[MessageHandler(filters.Regex("^(Настройки)$"), settings_menu)],
    states={
        SEL: [MessageHandler(filters.TEXT & ~filters.COMMAND, settings_select)],
        EDIT_VAL: [MessageHandler(filters.TEXT & ~filters.COMMAND, settings_value)],
    },
    fallbacks=[CommandHandler("start", settings_menu)],
    name="settings_handler",
    persistent=False,
)
