"""Group management module for multi-user mode."""
import logging
from sqlalchemy import select

from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    ConversationHandler, CommandHandler, MessageHandler, filters, ContextTypes
)

from db.session import get_session
from db.models import User, Group, GroupMember

logger = logging.getLogger(__name__)

(MENU, CREATE_NAME, JOIN_CODE, MEMBERS_LIST, DELETE_CONFIRM) = range(5)

T = {
    "btn_create": "Создать группу",
    "btn_join": "Присоединиться",
    "btn_my_groups": "Мои группы",
    "btn_back": "Назад",
    "menu": "Управление группами:",
    "create_name": "Введи название группы:",
    "group_created": "Группа '{name}' создана! Код приглашения: {code}",
    "join_prompt": "Введи код приглашения (ID группы):",
    "join_ok": "Ты присоединился к группе '{name}'!",
    "join_not_found": "Группа не найдена",
    "already_member": "Ты уже в этой группе",
    "no_groups": "У тебя нет групп",
    "my_groups_title": "Твои группы:\n\n{groups}",
    "group_row": "{id}. {name} — {member_count} участников",
    "members_title": "Участники группы '{name}':\n{members}",
    "member_row": "{role}: @{username}",
    "delete_confirm": "Удалить группу '{name}'? Все участники будут отчислены.",
    "delete_ok": "Группа '{name}' удалена",
    "not_creator": "Только создатель может удалить группу",
}


async def get_or_create_user(session, telegram_id, username=""):
    stmt = select(User).where(User.telegram_id == telegram_id)
    user = (await session.execute(stmt)).scalar_one_or_none()
    if not user:
        user = User(telegram_id=telegram_id, username=username)
        session.add(user)
        await session.commit()
    return user


async def groups_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [KeyboardButton(T["btn_create"]), KeyboardButton(T["btn_join"])],
        [KeyboardButton(T["btn_my_groups"])],
        [KeyboardButton(T["btn_back"])],
    ]
    await update.message.reply_text(
        T["menu"],
        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )
    return MENU


async def create_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(T["create_name"])
    return CREATE_NAME


async def create_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = update.message.text.strip()
    if not name:
        await update.message.reply_text("Название не может быть пустым")
        return CREATE_NAME

    async with get_session() as session:
        if not session:
            await update.message.reply_text("Нет соединения с БД")
            return MENU
        user = await get_or_create_user(session, update.effective_user.id,
                                        update.effective_user.username or "")
        group = Group(name=name, created_by_user_id=user.id)
        session.add(group)
        await session.flush()
        member = GroupMember(group_id=group.id, user_id=user.id, role="admin")
        session.add(member)
        await session.commit()

    await update.message.reply_text(
        T["group_created"].format(name=name, code=group.id)
    )
    return MENU


async def join_prompt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(T["join_prompt"])
    return JOIN_CODE


async def join_code(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        group_id = int(update.message.text.strip())
    except ValueError:
        await update.message.reply_text("Введи число — ID группы")
        return JOIN_CODE

    async with get_session() as session:
        if not session:
            await update.message.reply_text("Нет соединения с БД")
            return MENU
        group = await session.get(Group, group_id)
        if not group:
            await update.message.reply_text(T["join_not_found"])
            return MENU
        user = await get_or_create_user(session, update.effective_user.id,
                                        update.effective_user.username or "")
        stmt = select(GroupMember).where(
            GroupMember.group_id == group_id,
            GroupMember.user_id == user.id
        )
        existing = (await session.execute(stmt)).scalar_one_or_none()
        if existing:
            await update.message.reply_text(T["already_member"])
            return MENU
        member = GroupMember(group_id=group_id, user_id=user.id)
        session.add(member)
        await session.commit()

    await update.message.reply_text(T["join_ok"].format(name=group.name))
    return MENU


async def my_groups(update: Update, context: ContextTypes.DEFAULT_TYPE):
    async with get_session() as session:
        if not session:
            await update.message.reply_text("Нет соединения с БД")
            return MENU
        user = await get_or_create_user(session, update.effective_user.id,
                                        update.effective_user.username or "")
        stmt = select(GroupMember).where(GroupMember.user_id == user.id)
        memberships = (await session.execute(stmt)).scalars().all()
        if not memberships:
            await update.message.reply_text(T["no_groups"])
            return MENU
        lines = []
        for m in memberships:
            g = await session.get(Group, m.group_id)
            if g:
                lines.append(
                    T["group_row"].format(id=g.id, name=g.name,
                                          member_count=len(g.members))
                )
        await update.message.reply_text(
            T["my_groups_title"].format(groups="\n".join(lines))
        )
    return MENU


async def groups_back(update: Update, context: ContextTypes.DEFAULT_TYPE):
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


groups_handler = ConversationHandler(
    entry_points=[MessageHandler(filters.Regex("^\u0413\u0440\u0443\u043F\u043F\u044B$"), groups_menu)],
    states={
        MENU: [
            MessageHandler(filters.Regex(f"^{T['btn_create']}$"), create_start),
            MessageHandler(filters.Regex(f"^{T['btn_join']}$"), join_prompt),
            MessageHandler(filters.Regex(f"^{T['btn_my_groups']}$"), my_groups),
            MessageHandler(filters.Regex(f"^{T['btn_back']}$"), groups_back),
        ],
        CREATE_NAME: [
            MessageHandler(filters.TEXT & ~filters.COMMAND, create_name),
        ],
        JOIN_CODE: [
            MessageHandler(filters.TEXT & ~filters.COMMAND, join_code),
        ],
        MEMBERS_LIST: [],
        DELETE_CONFIRM: [],
    },
    fallbacks=[CommandHandler("start", groups_back)],
    name="groups_handler",
    persistent=False,
)
