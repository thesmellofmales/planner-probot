"""Category CRUD via Telegram bot."""
import logging
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    ConversationHandler, CommandHandler, MessageHandler, filters
)

logger = logging.getLogger(__name__)

(SEL, ADD_NAME, ADD_LIMIT, EDIT_FIELD, EDIT_VAL, DEL_CONFIRM) = range(6)

T = {
    "title": "Категории расходов:\n\n",
    "item": "{num}. {name}",
    "empty": "Категорий нет. Нажми Добавить категорию",
    "add_btn": "Добавить категорию",
    "back": "Назад",
    "name_q": "Название категории:",
    "limit_q": "Месячный лимит (число) или /skip:",
    "edit_menu": "Редактирование: {name}\n\nЧто изменить?",
    "edit_name": "Название",
    "edit_limit": "Лимит",
    "edit_del": "Удалить",
    "edit_done": "Готово",
    "field_name": "Новое название:",
    "field_limit": "Новый лимит или /skip:",
    "deleted": "Категория удалена",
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


def get_categories(user_db_id):
    from db.session import get_session
    from db.models import Category
    session = get_session()
    try:
        cats = session.query(Category).filter(
            (Category.user_id == user_db_id) | (Category.user_id.is_(None))
        ).all()
        return cats
    finally:
        session.close()


async def categories_menu(update, context):
    user_id = get_user_id(update.effective_user.id)
    if not user_id:
        await update.message.reply_text("Сначала /start")
        return ConversationHandler.END
    cats = get_categories(user_id)
    keyboard = []
    for i, c in enumerate(cats):
        keyboard.append([KeyboardButton(f"{i+1}. {c.name}")])
    keyboard.append([KeyboardButton(T["add_btn"])])
    keyboard.append([KeyboardButton(T["back"])])
    text = T["title"]
    for i, c in enumerate(cats):
        limit = f" ({c.monthly_limit:.0f})" if c.monthly_limit else ""
        text += T["item"].format(num=i+1, name=c.name) + limit + "\n"
    if not cats:
        text += T["empty"]
    context.user_data["cat_list"] = cats
    await update.message.reply_text(
        text, reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )
    return SEL


async def cat_select(update, context):
    text = update.message.text
    if text == T["back"]:
        return ConversationHandler.END
    if text == T["add_btn"]:
        await update.message.reply_text(T["name_q"])
        return ADD_NAME
    try:
        idx = int(text.split(".")[0]) - 1
        cats = context.user_data.get("cat_list", [])
        if 0 <= idx < len(cats):
            context.user_data["edit_cat"] = cats[idx]
            c = cats[idx]
            text = T["edit_menu"].format(name=c.name)
            text += f"\n{chr(128176)} Лимит: {c.monthly_limit:.0f}" if c.monthly_limit else ""
            keyboard = [
                [KeyboardButton(T["edit_name"]), KeyboardButton(T["edit_limit"])],
                [KeyboardButton(T["edit_del"])],
                [KeyboardButton(T["edit_done"])],
            ]
            await update.message.reply_text(
                text, reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
            )
            return EDIT_FIELD
    except (ValueError, IndexError):
        pass
    await categories_menu(update, context)
    return SEL


async def add_name(update, context):
    text = update.message.text
    if text == T["back"]:
        return ConversationHandler.END
    context.user_data["new_cat_name"] = text
    await update.message.reply_text(T["limit_q"])
    return ADD_LIMIT


async def add_limit(update, context):
    text = update.message.text
    if text == T["back"]:
        return ConversationHandler.END
    limit = 0
    if text != "/skip":
        try:
            limit = float(text.replace(",", ".").replace(" ", ""))
        except ValueError:
            await update.message.reply_text(T["invalid_num"])
            return ADD_LIMIT
    from db.session import get_session
    from db.models import Category
    user_db_id = get_user_id(update.effective_user.id)
    session = get_session()
    try:
        cat = Category(
            user_id=user_db_id,
            name=context.user_data["new_cat_name"],
            monthly_limit=limit,
        )
        session.add(cat)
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
    if text == T["edit_name"]:
        await update.message.reply_text(T["field_name"])
    elif text == T["edit_limit"]:
        await update.message.reply_text(T["field_limit"])
    return EDIT_VAL


async def edit_value(update, context):
    text = update.message.text
    if text == T["back"]:
        return ConversationHandler.END
    field = context.user_data["edit_field"]
    cat = context.user_data["edit_cat"]
    from db.session import get_session
    session = get_session()
    try:
        c = session.merge(cat)
        if field == T["edit_name"]:
            c.name = text
        elif field == T["edit_limit"]:
            if text == "/skip":
                c.monthly_limit = 0
            else:
                try:
                    c.monthly_limit = float(text.replace(",", ".").replace(" ", ""))
                except ValueError:
                    await update.message.reply_text(T["invalid_num"])
                    return EDIT_VAL
        session.commit()
        await update.message.reply_text(T["saved"])
    finally:
        session.close()
    return ConversationHandler.END


async def delete_confirm(update, context):
    text = update.message.text
    if "Да" in text:
        cat = context.user_data["edit_cat"]
        from db.session import get_session
        session = get_session()
        try:
            c = session.merge(cat)
            session.delete(c)
            session.commit()
            await update.message.reply_text(T["deleted"])
        finally:
            session.close()
    return ConversationHandler.END


categories_handler = ConversationHandler(
    entry_points=[MessageHandler(filters.Regex("^(Категории)$"), categories_menu)],
    states={
        SEL: [MessageHandler(filters.TEXT & ~filters.COMMAND, cat_select)],
        ADD_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_name)],
        ADD_LIMIT: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_limit)],
        EDIT_FIELD: [MessageHandler(filters.TEXT & ~filters.COMMAND, edit_field)],
        EDIT_VAL: [MessageHandler(filters.TEXT & ~filters.COMMAND, edit_value)],
        DEL_CONFIRM: [MessageHandler(filters.TEXT & ~filters.COMMAND, delete_confirm)],
    },
    fallbacks=[CommandHandler("start", categories_menu)],
    name="categories_handler",
    persistent=False,
)
