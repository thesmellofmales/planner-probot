"""Reminder manager via Telegram bot."""
import logging
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    ConversationHandler, CommandHandler, MessageHandler, filters
)

logger = logging.getLogger(__name__)

(SEL, TYPE_CHOOSE, ADD_TITLE, ADD_TIME, ADD_MSG, CONFIRM,
 EDIT_SEL, EDIT_VAL, DEL_CONFIRM) = range(9)

T = {
    "title": "Напоминания:\n\n",
    "item": "{num}. {icon}{title} [{stype}] {'вкл' if enabled else 'выкл'}\n",
    "empty": "Напоминаний нет. Нажми Создать",
    "add_btn": "Создать",
    "back": "Назад",
    "type_q": "Тип напоминания:",
    "type_fixed": "Фиксированное время",
    "type_interval": "Каждые N минут",
    "type_deadline": "За N дней до",
    "title_q": "Заголовок:",
    "time_q": "Время (ЧЧ:ММ) или интервал (число минут):",
    "msg_q": "Текст напоминания (или /skip):",
    "confirm_q": "Создать напоминание?\n\n{title}\nТип: {stype}\nВремя: {time}",
    "confirm_y": "Да",
    "confirm_n": "Нет",
    "edit_menu": "Редактирование: {title}\n\nЧто изменить?",
    "edit_title": "Заголовок",
    "edit_time": "Время",
    "edit_msg": "Текст",
    "edit_toggle": "Вкл/Выкл",
    "edit_del": "Удалить",
    "edit_done": "Готово",
    "deleted": "Удалено",
    "saved": "Сохранено!",
    "created": "Напоминание создано!",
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


def get_reminders(user_db_id):
    from db.session import get_session
    from db.models import Reminder
    session = get_session()
    try:
        return session.query(Reminder).filter_by(user_id=user_db_id).all()
    finally:
        session.close()


async def reminders_menu(update, context):
    user_id = get_user_id(update.effective_user.id)
    if not user_id:
        await update.message.reply_text("Сначала /start")
        return ConversationHandler.END
    reminders = get_reminders(user_id)
    keyboard = []
    for i, r in enumerate(reminders):
        keyboard.append([KeyboardButton(f"{i+1}. {r.title}")])
    keyboard.append([KeyboardButton(T["add_btn"])])
    keyboard.append([KeyboardButton(T["back"])])
    text = T["title"]
    type_labels = {"fixed": "фикс", "interval": "инт", "deadline": "дедлайн"}
    for i, r in enumerate(reminders):
        icon = {True: "V", False: "."}[r.enabled]
        stype = type_labels.get(r.schedule_type, r.schedule_type)
        text += T["item"].format(
            num=i+1, icon=icon, title=r.title, stype=stype,
            enabled=r.enabled
        )
    if not reminders:
        text += T["empty"]
    context.user_data["reminder_list"] = reminders
    await update.message.reply_text(
        text, reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )
    return SEL


async def reminder_select(update, context):
    text = update.message.text
    if text == T["back"]:
        return ConversationHandler.END
    if text == T["add_btn"]:
        keyboard = [
            [KeyboardButton(T["type_fixed"])],
            [KeyboardButton(T["type_interval"])],
            [KeyboardButton(T["type_deadline"])],
            [KeyboardButton(T["back"])],
        ]
        await update.message.reply_text(
            T["type_q"],
            reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
        )
        return TYPE_CHOOSE
    try:
        idx = int(text.split(".")[0]) - 1
        reminders = context.user_data.get("reminder_list", [])
        if 0 <= idx < len(reminders):
            context.user_data["edit_reminder"] = reminders[idx]
            r = reminders[idx]
            stype = {"fixed": "фиксированное", "interval": "интервал",
                     "deadline": "дедлайн"}.get(r.schedule_type, r.schedule_type)
            time_str = r.fixed_time or str(r.interval_minutes) + " мин" or str(r.deadline_days_before) + " дн"
            text = T["edit_menu"].format(title=r.title)
            text += f"\nТип: {stype}"
            text += f"\nВремя: {time_str}"
            text += f"\nТекст: {r.message or 'нет'}"
            text += f"\nСтатус: {'вкл' if r.enabled else 'выкл'}"
            keyboard = [
                [KeyboardButton(T["edit_title"]), KeyboardButton(T["edit_time"])],
                [KeyboardButton(T["edit_msg"]), KeyboardButton(T["edit_toggle"])],
                [KeyboardButton(T["edit_del"])],
                [KeyboardButton(T["edit_done"])],
            ]
            await update.message.reply_text(
                text, reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
            )
            return EDIT_SEL
    except (ValueError, IndexError):
        pass
    await reminders_menu(update, context)
    return SEL


async def choose_type(update, context):
    text = update.message.text
    if text == T["back"]:
        return ConversationHandler.END
    if text == T["type_fixed"]:
        context.user_data["reminder_type"] = "fixed"
    elif text == T["type_interval"]:
        context.user_data["reminder_type"] = "interval"
    elif text == T["type_deadline"]:
        context.user_data["reminder_type"] = "deadline"
    else:
        return TYPE_CHOOSE
    await update.message.reply_text(T["title_q"])
    return ADD_TITLE


async def add_title(update, context):
    text = update.message.text
    if text == T["back"]:
        return ConversationHandler.END
    context.user_data["reminder_title"] = text
    await update.message.reply_text(T["time_q"])
    return ADD_TIME


async def add_time(update, context):
    text = update.message.text
    if text == T["back"]:
        return ConversationHandler.END
    rtype = context.user_data["reminder_type"]
    if rtype == "fixed":
        context.user_data["reminder_time_val"] = text
        context.user_data["reminder_interval"] = None
        context.user_data["reminder_deadline"] = None
    elif rtype == "interval":
        try:
            context.user_data["reminder_interval"] = int(text)
            context.user_data["reminder_time_val"] = None
            context.user_data["reminder_deadline"] = None
        except ValueError:
            await update.message.reply_text("Введи число минут")
            return ADD_TIME
    elif rtype == "deadline":
        try:
            context.user_data["reminder_deadline"] = int(text)
            context.user_data["reminder_time_val"] = None
            context.user_data["reminder_interval"] = None
        except ValueError:
            await update.message.reply_text("Введи число дней")
            return ADD_TIME
    await update.message.reply_text(T["msg_q"])
    return ADD_MSG


async def add_msg(update, context):
    text = update.message.text
    if text in (T["back"], "/skip"):
        context.user_data["reminder_msg"] = ""
    else:
        context.user_data["reminder_msg"] = text
    title = context.user_data["reminder_title"]
    rtype = context.user_data["reminder_type"]
    time_val = (context.user_data.get("reminder_time_val")
                or str(context.user_data.get("reminder_interval", "")) + " мин"
                or str(context.user_data.get("reminder_deadline", "")) + " дн")
    stype_label = {"fixed": "фикс", "interval": "инт", "deadline": "дедлайн"}
    keyboard = [
        [KeyboardButton(T["confirm_y"]), KeyboardButton(T["confirm_n"])],
    ]
    await update.message.reply_text(
        T["confirm_q"].format(title=title, stype=stype_label[rtype], time=time_val),
        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )
    return CONFIRM


async def create_reminder(update, context):
    text = update.message.text
    if text != T["confirm_y"]:
        return ConversationHandler.END
    from db.session import get_session
    from db.models import Reminder
    user_db_id = get_user_id(update.effective_user.id)
    session = get_session()
    try:
        r = Reminder(
            user_id=user_db_id,
            reminder_type="custom",
            title=context.user_data["reminder_title"],
            message=context.user_data.get("reminder_msg", ""),
            schedule_type=context.user_data["reminder_type"],
            fixed_time=context.user_data.get("reminder_time_val"),
            interval_minutes=context.user_data.get("reminder_interval"),
            deadline_days_before=context.user_data.get("reminder_deadline"),
        )
        session.add(r)
        session.commit()
        await update.message.reply_text(T["created"])
    finally:
        session.close()
    return ConversationHandler.END


async def edit_select(update, context):
    text = update.message.text
    if text == T["edit_done"]:
        await update.message.reply_text(T["saved"])
        return ConversationHandler.END
    r = context.user_data["edit_reminder"]
    if text == T["edit_del"]:
        keyboard = [[KeyboardButton("Да, удалить"), KeyboardButton("Нет")]]
        await update.message.reply_text("Точно удалить?",
                                        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True))
        return DEL_CONFIRM
    if text == T["edit_toggle"]:
        from db.session import get_session
        session = get_session()
        try:
            r2 = session.merge(r)
            r2.enabled = not r2.enabled
            session.commit()
            await update.message.reply_text(
                f"Напоминание {'включено' if r2.enabled else 'выключено'}"
            )
        finally:
            session.close()
        await reminders_menu(update, context)
        return SEL
    context.user_data["edit_rem_field"] = text
    prompts = {
        T["edit_title"]: "Новый заголовок:",
        T["edit_time"]: "Новое время:",
        T["edit_msg"]: "Новый текст (или /skip):",
    }
    await update.message.reply_text(prompts.get(text, "Введи значение:"))
    return EDIT_VAL


async def edit_value(update, context):
    text = update.message.text
    if text == T["back"]:
        return ConversationHandler.END
    field = context.user_data["edit_rem_field"]
    r = context.user_data["edit_reminder"]
    from db.session import get_session
    session = get_session()
    try:
        r2 = session.merge(r)
        if field == T["edit_title"]:
            r2.title = text
        elif field == T["edit_time"]:
            if r2.schedule_type == "fixed":
                r2.fixed_time = text
            elif r2.schedule_type == "interval":
                try:
                    r2.interval_minutes = int(text)
                except ValueError:
                    await update.message.reply_text("Введи число минут")
                    return EDIT_VAL
            elif r2.schedule_type == "deadline":
                try:
                    r2.deadline_days_before = int(text)
                except ValueError:
                    await update.message.reply_text("Введи число дней")
                    return EDIT_VAL
        elif field == T["edit_msg"]:
            r2.message = "" if text == "/skip" else text
        session.commit()
        await update.message.reply_text(T["saved"])
    finally:
        session.close()
    return ConversationHandler.END


async def delete_confirm(update, context):
    text = update.message.text
    if "Да" in text:
        r = context.user_data["edit_reminder"]
        from db.session import get_session
        session = get_session()
        try:
            r2 = session.merge(r)
            session.delete(r2)
            session.commit()
            await update.message.reply_text(T["deleted"])
        finally:
            session.close()
    return ConversationHandler.END


reminders_handler = ConversationHandler(
    entry_points=[MessageHandler(filters.Regex("^(Напоминания)$"), reminders_menu)],
    states={
        SEL: [MessageHandler(filters.TEXT & ~filters.COMMAND, reminder_select)],
        TYPE_CHOOSE: [MessageHandler(filters.TEXT & ~filters.COMMAND, choose_type)],
        ADD_TITLE: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_title)],
        ADD_TIME: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_time)],
        ADD_MSG: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_msg)],
        CONFIRM: [MessageHandler(filters.TEXT & ~filters.COMMAND, create_reminder)],
        EDIT_SEL: [MessageHandler(filters.TEXT & ~filters.COMMAND, edit_select)],
        EDIT_VAL: [MessageHandler(filters.TEXT & ~filters.COMMAND, edit_value)],
        DEL_CONFIRM: [MessageHandler(filters.TEXT & ~filters.COMMAND, delete_confirm)],
    },
    fallbacks=[CommandHandler("start", reminders_menu)],
    name="reminders_handler",
    persistent=False,
)
