"""Goal CRUD via Telegram bot."""
import logging
from datetime import datetime, date
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    ConversationHandler, CommandHandler, MessageHandler, filters
)

logger = logging.getLogger(__name__)

(SEL_GOAL, ADD_NAME, ADD_AMOUNT, ADD_DEADLINE, ADD_SHARED,
 EDIT_FIELD, EDIT_VALUE, DEL_CONFIRM) = range(8)

T = {
    "title": "Ваши цели:\n\n",
    "item": "{num}. {name} --- {cur}/{base} {cur}{completed}\n",
    "empty": "Целей пока нет. Нажми Добавить цель",
    "add_btn": "Добавить цель",
    "back": "Назад",
    "sel_prompt": "Выбери цель для редактирования:",
    "name_q": "Введи название цели:",
    "amount_q": "Сумма цели (число):",
    "deadline_q": "Дедлайн (ДД.ММ.ГГГГ или /skip):",
    "shared_q": "Общая цель для всех? (Да / Нет):",
    "shared_y": "Да",
    "shared_n": "Нет",
    "edit_menu": "Редактирование: {name}\n\nЧто изменить?",
    "edit_name": "Название",
    "edit_amount": "Сумма",
    "edit_deadline": "Дедлайн",
    "edit_shared": "Тип",
    "edit_del": "Удалить",
    "edit_done": "Готово",
    "field_name": "Введи новое название:",
    "field_amount": "Введи новую сумму:",
    "field_deadline": "Введи новый дедлайн (ДД.ММ.ГГГГ) или /skip:",
    "deleted": "Цель удалена",
    "saved": "Цель сохранена!",
    "invalid_num": "Введи число",
    "invalid_date": "Неверный формат даты. Используй ДД.ММ.ГГГГ",
}


def get_goals(user_db_id):
    from db.session import get_session
    from db.models import Goal as GoalModel
    session = get_session()
    try:
        goals = session.query(GoalModel).filter(
            (GoalModel.user_id == user_db_id) | (GoalModel.is_shared == True)
        ).all()
        return goals
    finally:
        session.close()


def get_user_id(telegram_id):
    from db.session import get_session
    from db.models import User
    session = get_session()
    try:
        user = session.query(User).filter_by(telegram_id=telegram_id).first()
        return user.id if user else None
    finally:
        session.close()


async def goals_menu(update, context):
    user_id = get_user_id(update.effective_user.id)
    if not user_id:
        await update.message.reply_text("Сначала /start")
        return ConversationHandler.END
    goals = get_goals(user_id)
    keyboard = []
    for i, g in enumerate(goals):
        shared = "(общая)" if g.is_shared else "(личная)"
        done = " [OK]" if g.completed else ""
        keyboard.append([KeyboardButton(f"{i+1}. {g.name} {done}")])
    keyboard.append([KeyboardButton(T["add_btn"])])
    keyboard.append([KeyboardButton(T["back"])])
    text = T["title"]
    for i, g in enumerate(goals):
        cur = g.current_amount if g.current_amount else 0
        base = g.base_amount if g.base_amount else 0
        shared = "общ" if g.is_shared else "лич"
        done = " OK" if g.completed else ""
        text += T["item"].format(
            num=i+1, name=g.name, cur=cur, base=base, shared=shared, completed=done
        )
    if not goals:
        text += T["empty"]
    context.user_data["goal_list"] = goals
    await update.message.reply_text(
        text, reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )
    return SEL_GOAL


async def goal_select(update, context):
    text = update.message.text
    if text == T["back"]:
        return ConversationHandler.END
    if text == T["add_btn"]:
        await update.message.reply_text(T["name_q"])
        return ADD_NAME
    try:
        idx = int(text.split(".")[0]) - 1
        goals = context.user_data.get("goal_list", [])
        if 0 <= idx < len(goals):
            context.user_data["edit_goal"] = goals[idx]
            g = goals[idx]
            shared_t = "общая" if g.is_shared else "личная"
            deadline_t = g.deadline.strftime("%d.%m.%Y") if g.deadline else "нет"
            text = T["edit_menu"].format(name=g.name)
            text += f"\n{chr(128176)} Сумма: {g.current_amount or 0}/{g.base_amount or 0}"
            text += f"\n{chr(128197)} Дедлайн: {deadline_t}"
            text += f"\n{chr(128101)} Тип: {shared_t}"
            text += f"\n{chr(128276)} Напомнить за: {g.reminder_before_days} дн."
            text += f"\n{chr(128200)} Выполнена: {'да' if g.completed else 'нет'}"
            keyboard = [
                [KeyboardButton(T["edit_name"]), KeyboardButton(T["edit_amount"])],
                [KeyboardButton(T["edit_deadline"]), KeyboardButton(T["edit_shared"])],
                [KeyboardButton(T["edit_del"])],
                [KeyboardButton(T["edit_done"])],
            ]
            await update.message.reply_text(
                text, reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
            )
            return EDIT_FIELD
    except (ValueError, IndexError):
        pass
    await goals_menu(update, context)
    return SEL_GOAL


async def goal_add_name(update, context):
    text = update.message.text
    if text == T["back"]:
        return ConversationHandler.END
    context.user_data["new_goal_name"] = text
    await update.message.reply_text(T["amount_q"])
    return ADD_AMOUNT


async def goal_add_amount(update, context):
    text = update.message.text
    if text == T["back"]:
        return ConversationHandler.END
    try:
        amount = float(text.replace(",", ".").replace(" ", ""))
        context.user_data["new_goal_amount"] = amount
        await update.message.reply_text(T["deadline_q"])
        return ADD_DEADLINE
    except ValueError:
        await update.message.reply_text(T["invalid_num"])
        return ADD_AMOUNT


async def goal_add_deadline(update, context):
    text = update.message.text
    if text == T["back"]:
        return ConversationHandler.END
    if text == "/skip":
        context.user_data["new_goal_deadline"] = None
    else:
        try:
            parts = text.split(".")
            day, month, year = int(parts[0]), int(parts[1]), int(parts[2])
            context.user_data["new_goal_deadline"] = date(year, month, day)
        except Exception:
            await update.message.reply_text(T["invalid_date"])
            return ADD_DEADLINE
    keyboard = [
        [KeyboardButton(T["shared_y"]), KeyboardButton(T["shared_n"])],
        [KeyboardButton(T["back"])],
    ]
    await update.message.reply_text(T["shared_q"],
                                    reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True))
    return ADD_SHARED


async def goal_add_shared(update, context):
    text = update.message.text
    if text == T["back"]:
        return ConversationHandler.END
    is_shared = T["shared_y"] in text
    from db.session import get_session
    from db.models import Goal as GoalModel
    user_db_id = get_user_id(update.effective_user.id)
    session = get_session()
    try:
        goal = GoalModel(
            user_id=user_db_id,
            name=context.user_data["new_goal_name"],
            base_amount=context.user_data["new_goal_amount"],
            deadline=context.user_data.get("new_goal_deadline"),
            is_shared=is_shared,
        )
        session.add(goal)
        session.commit()
        await update.message.reply_text(T["saved"])
    finally:
        session.close()
    return ConversationHandler.END


async def goal_edit_field(update, context):
    text = update.message.text
    if text == T["edit_done"]:
        await update.message.reply_text(T["saved"])
        return ConversationHandler.END
    if text == T["edit_del"]:
        keyboard = [
            [KeyboardButton("Да, удалить"), KeyboardButton("Нет")]
        ]
        await update.message.reply_text("Точно удалить?",
                                        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True))
        return DEL_CONFIRM
    if text == T["edit_name"]:
        await update.message.reply_text(T["field_name"])
    elif text == T["edit_amount"]:
        await update.message.reply_text(T["field_amount"])
    elif text == T["edit_deadline"]:
        await update.message.reply_text(T["field_deadline"])
    elif text == T["edit_shared"]:
        keyboard = [
            [KeyboardButton(T["shared_y"]), KeyboardButton(T["shared_n"])],
        ]
        await update.message.reply_text("Сделать общей?",
                                        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True))
    context.user_data["edit_field"] = text
    return EDIT_VALUE


async def goal_edit_value(update, context):
    text = update.message.text
    if text == T["back"]:
        return ConversationHandler.END
    field = context.user_data["edit_field"]
    goal = context.user_data["edit_goal"]
    from db.session import get_session
    session = get_session()
    try:
        g = session.merge(goal)
        if field == T["edit_name"]:
            g.name = text
        elif field == T["edit_amount"]:
            try:
                g.base_amount = float(text.replace(",", ".").replace(" ", ""))
            except ValueError:
                await update.message.reply_text(T["invalid_num"])
                return EDIT_VALUE
        elif field == T["edit_deadline"]:
            if text == "/skip":
                g.deadline = None
            else:
                try:
                    parts = text.split(".")
                    g.deadline = date(int(parts[2]), int(parts[1]), int(parts[0]))
                except Exception:
                    await update.message.reply_text(T["invalid_date"])
                    return EDIT_VALUE
        elif field == T["edit_shared"]:
            g.is_shared = T["shared_y"] in text
        session.commit()
        await update.message.reply_text(T["saved"])
    finally:
        session.close()
    return ConversationHandler.END


async def goal_delete_confirm(update, context):
    text = update.message.text
    if "Да" in text:
        goal = context.user_data["edit_goal"]
        from db.session import get_session
        session = get_session()
        try:
            g = session.merge(goal)
            session.delete(g)
            session.commit()
            await update.message.reply_text(T["deleted"])
        finally:
            session.close()
    return ConversationHandler.END


goals_handler = ConversationHandler(
    entry_points=[MessageHandler(filters.Regex("^(Цели)$"), goals_menu)],
    states={
        SEL_GOAL: [MessageHandler(filters.TEXT & ~filters.COMMAND, goal_select)],
        ADD_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, goal_add_name)],
        ADD_AMOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, goal_add_amount)],
        ADD_DEADLINE: [MessageHandler(filters.TEXT & ~filters.COMMAND, goal_add_deadline)],
        ADD_SHARED: [MessageHandler(filters.TEXT & ~filters.COMMAND, goal_add_shared)],
        EDIT_FIELD: [MessageHandler(filters.TEXT & ~filters.COMMAND, goal_edit_field)],
        EDIT_VALUE: [MessageHandler(filters.TEXT & ~filters.COMMAND, goal_edit_value)],
        DEL_CONFIRM: [MessageHandler(filters.TEXT & ~filters.COMMAND, goal_delete_confirm)],
    },
    fallbacks=[CommandHandler("start", goals_menu)],
    name="goals_handler",
    persistent=False,
)
