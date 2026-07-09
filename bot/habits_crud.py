"""Habit CRUD via Telegram bot."""
import logging
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    ConversationHandler, CommandHandler, MessageHandler, filters
)

logger = logging.getLogger(__name__)

(SEL, ADD_NAME, ADD_MULT, ADD_TIME, ADD_DAYS, ADD_SHARED,
 EDIT_FIELD, EDIT_VAL, DEL_CONFIRM) = range(9)

T = {
    "title": "Привычки:\n\n",
    "item": "{num}. {name} ({mult} р.)\n",
    "empty": "Привычек нет. Нажми Добавить привычку",
    "add_btn": "Добавить привычку",
    "back": "Назад",
    "name_q": "Название привычки:",
    "mult_q": "Стоимость в рублях за день (число):",
    "time_q": "Время напоминания (ЧЧ:ММ) или /skip:",
    "days_q": "Дни напоминания (через запятую ПН, ВТ, СР, ЧТ, ПТ, СБ, ВС) или /skip:",
    "shared_q": "Общая привычка? (Да / Нет):",
    "shared_y": "Да",
    "shared_n": "Нет",
    "edit_menu": "Редактирование: {name}\n\nЧто изменить?",
    "edit_name": "Название",
    "edit_mult": "Стоимость",
    "edit_time": "Время",
    "edit_days": "Дни",
    "edit_shared": "Тип",
    "edit_del": "Удалить",
    "edit_done": "Готово",
    "field_name": "Новое название:",
    "field_mult": "Новая стоимость:",
    "field_time": "Новое время (ЧЧ:ММ) или /skip:",
    "field_days": "Новые дни или /skip:",
    "field_shared": "Сделать общей?",
    "deleted": "Привычка удалена",
    "saved": "Сохранено!",
    "invalid_num": "Введи число",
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


def get_habits(user_db_id):
    from db.session import get_session
    from db.models import Habit
    session = get_session()
    try:
        habits = session.query(Habit).filter(
            (Habit.user_id == user_db_id) | (Habit.is_shared == True)
        ).all()
        return habits
    finally:
        session.close()


async def habits_menu(update, context):
    user_id = get_user_id(update.effective_user.id)
    if not user_id:
        await update.message.reply_text("Сначала /start")
        return ConversationHandler.END
    habits = get_habits(user_id)
    keyboard = []
    for i, h in enumerate(habits):
        keyboard.append([KeyboardButton(f"{i+1}. {h.name}")])
    keyboard.append([KeyboardButton(T["add_btn"])])
    keyboard.append([KeyboardButton(T["back"])])
    text = T["title"]
    for i, h in enumerate(habits):
        text += T["item"].format(num=i+1, name=h.name, mult=h.multiplier)
    if not habits:
        text += T["empty"]
    context.user_data["habit_list"] = habits
    await update.message.reply_text(
        text, reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )
    return SEL


async def habit_select(update, context):
    text = update.message.text
    if text == T["back"]:
        return ConversationHandler.END
    if text == T["add_btn"]:
        await update.message.reply_text(T["name_q"])
        return ADD_NAME
    try:
        idx = int(text.split(".")[0]) - 1
        habits = context.user_data.get("habit_list", [])
        if 0 <= idx < len(habits):
            context.user_data["edit_habit"] = habits[idx]
            h = habits[idx]
            text = T["edit_menu"].format(name=h.name)
            text += f"\n{chr(128176)} {h.multiplier} р."
            text += f"\n{chr(128339)} Время: {h.reminder_time or 'нет'}"
            text += f"\n{chr(128197)} Дни: {', '.join(h.reminder_days) if h.reminder_days else 'нет'}"
            text += f"\n{chr(128101)} Тип: {'общая' if h.is_shared else 'личная'}"
            keyboard = [
                [KeyboardButton(T["edit_name"]), KeyboardButton(T["edit_mult"])],
                [KeyboardButton(T["edit_time"]), KeyboardButton(T["edit_days"])],
                [KeyboardButton(T["edit_shared"])],
                [KeyboardButton(T["edit_del"])],
                [KeyboardButton(T["edit_done"])],
            ]
            await update.message.reply_text(
                text, reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
            )
            return EDIT_FIELD
    except (ValueError, IndexError):
        pass
    await habits_menu(update, context)
    return SEL


async def add_name(update, context):
    text = update.message.text
    if text == T["back"]:
        return ConversationHandler.END
    context.user_data["new_name"] = text
    await update.message.reply_text(T["mult_q"])
    return ADD_MULT


async def add_mult(update, context):
    text = update.message.text
    if text == T["back"]:
        return ConversationHandler.END
    try:
        context.user_data["new_mult"] = int(text)
        await update.message.reply_text(T["time_q"])
        return ADD_TIME
    except ValueError:
        await update.message.reply_text(T["invalid_num"])
        return ADD_MULT


async def add_time(update, context):
    text = update.message.text
    if text in (T["back"], "/skip"):
        context.user_data["new_time"] = None
    else:
        context.user_data["new_time"] = text
    await update.message.reply_text(T["days_q"])
    return ADD_DAYS


async def add_days(update, context):
    text = update.message.text
    if text in (T["back"], "/skip"):
        context.user_data["new_days"] = None
    else:
        days = [d.strip().upper() for d in text.split(",")]
        context.user_data["new_days"] = days
    keyboard = [
        [KeyboardButton(T["shared_y"]), KeyboardButton(T["shared_n"])],
    ]
    await update.message.reply_text(T["shared_q"],
                                    reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True))
    return ADD_SHARED


async def add_shared(update, context):
    text = update.message.text
    if text == T["back"]:
        return ConversationHandler.END
    is_shared = T["shared_y"] in text
    from db.session import get_session
    from db.models import Habit
    user_db_id = get_user_id(update.effective_user.id)
    session = get_session()
    try:
        habit = Habit(
            user_id=user_db_id,
            name=context.user_data["new_name"],
            multiplier=context.user_data["new_mult"],
            reminder_time=context.user_data.get("new_time"),
            reminder_days=context.user_data.get("new_days"),
            is_shared=is_shared,
        )
        session.add(habit)
        session.commit()
        await update.message.reply_text(T["saved"])
    finally:
        session.close()
    return ConversationHandler.END


async def edit_field(update, context):
    text = update.message.text
    if text == T["edit_done"]:
        await update.message.reply_text(T["saved"])
        return ConversationHandler.END
    if text == T["edit_del"]:
        keyboard = [[KeyboardButton("Да, удалить"), KeyboardButton("Нет")]]
        await update.message.reply_text("Точно удалить?",
                                        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True))
        return DEL_CONFIRM
    context.user_data["edit_field"] = text
    prompts = {
        T["edit_name"]: T["field_name"],
        T["edit_mult"]: T["field_mult"],
        T["edit_time"]: T["field_time"],
        T["edit_days"]: T["field_days"],
        T["edit_shared"]: T["field_shared"],
    }
    if text == T["edit_shared"]:
        keyboard = [[KeyboardButton(T["shared_y"]), KeyboardButton(T["shared_n"])]]
        await update.message.reply_text(T["field_shared"],
                                        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True))
    else:
        await update.message.reply_text(prompts.get(text, "Введи значение:"))
    return EDIT_VAL


async def edit_value(update, context):
    text = update.message.text
    if text == T["back"]:
        return ConversationHandler.END
    field = context.user_data["edit_field"]
    habit = context.user_data["edit_habit"]
    from db.session import get_session
    session = get_session()
    try:
        h = session.merge(habit)
        if field == T["edit_name"]:
            h.name = text
        elif field == T["edit_mult"]:
            try:
                h.multiplier = int(text)
            except ValueError:
                await update.message.reply_text(T["invalid_num"])
                return EDIT_VAL
        elif field == T["edit_time"]:
            h.reminder_time = None if text == "/skip" else text
        elif field == T["edit_days"]:
            h.reminder_days = None if text == "/skip" else [d.strip().upper() for d in text.split(",")]
        elif field == T["edit_shared"]:
            h.is_shared = T["shared_y"] in text
        session.commit()
        await update.message.reply_text(T["saved"])
    finally:
        session.close()
    return ConversationHandler.END


async def delete_confirm(update, context):
    text = update.message.text
    if "Да" in text:
        habit = context.user_data["edit_habit"]
        from db.session import get_session
        session = get_session()
        try:
            h = session.merge(habit)
            session.delete(h)
            session.commit()
            await update.message.reply_text(T["deleted"])
        finally:
            session.close()
    return ConversationHandler.END


habits_crud_handler = ConversationHandler(
    entry_points=[MessageHandler(filters.Regex("^(Привычки)$"), habits_menu)],
    states={
        SEL: [MessageHandler(filters.TEXT & ~filters.COMMAND, habit_select)],
        ADD_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_name)],
        ADD_MULT: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_mult)],
        ADD_TIME: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_time)],
        ADD_DAYS: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_days)],
        ADD_SHARED: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_shared)],
        EDIT_FIELD: [MessageHandler(filters.TEXT & ~filters.COMMAND, edit_field)],
        EDIT_VAL: [MessageHandler(filters.TEXT & ~filters.COMMAND, edit_value)],
        DEL_CONFIRM: [MessageHandler(filters.TEXT & ~filters.COMMAND, delete_confirm)],
    },
    fallbacks=[CommandHandler("start", habits_menu)],
    name="habits_crud_handler",
    persistent=False,
)
