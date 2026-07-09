# -*- coding: utf-8 -*-
"""Telegram bot for Planner Pro. PostgreSQL + gamification."""
import os
import sys
import logging
from datetime import datetime, date
from pathlib import Path
from typing import Optional

# Ensure project root is on sys.path
_project_root = Path(__file__).resolve().parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from openpyxl import load_workbook, Workbook
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.constants import ParseMode
from telegram.ext import (
    Application, CommandHandler, MessageHandler, filters,
    ContextTypes, ConversationHandler
)

# Management handlers
from bot.goals import goals_handler
from bot.habits_crud import habits_crud_handler
from bot.categories import categories_handler
from bot.settings_crud import settings_handler
from bot.reminders import reminders_handler
from integrations.gcal_bot import gcal_handler
from bot.groups import groups_handler

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

BOT_TOKEN = os.getenv("BOT_TOKEN")
EXCEL_FILE = os.getenv("EXCEL_FILE", "Планер_July_2026.xlsx")
LOG_FILE = "logs/bot.log"
Path("logs").mkdir(exist_ok=True)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

HABIT_MENU = range(1)

T = {
    "greeting": ("\U0001F44B Привет! Я бот для твоего планера.\n\n"
                 "Выбирай действие:"),
    "excel_missing": "\u274C Excel-файл не загружен.\nЗапусти: python cli.py --year 2026 --month 7",
    "no_habits": "\u274C Привычки не найдены в файле",
    "btn_today": "\U0001F4CA Сегодня",
    "btn_week": "\U0001F4C5 Неделя",
    "btn_habit": "\u2705 Привычка",
    "btn_finance": "\U0001F4B0 Финансы",
    "btn_mood": "\U0001F60A Настроение",
    "btn_balance": "\U0001F4B8 Баланс",
    "btn_ai": "\U0001F916 AI-анализ",
    "btn_motivate": "\U0001F525 Мотивация",
    "btn_profile": "\U0001F3AE Профиль",
    "btn_achievements": "\U0001F3C6 Ачивки",
    "btn_quests": "\U0001F4CB Квесты",
    "btn_shop": "\U0001F3EA Магазин",
    "btn_leaderboard": "\U0001F3C5 Лидерборд",
    "btn_help": "\u2753 Помощь",
    "btn_manage": "\u2699\uFE0F Управление",
    "choose_habit": "\u2705 Какую привычку отметить?",
    "habit_done": "{name} — отмечено! +10 XP",
    "habit_invalid": "\u274C Неверный выбор. Нажми кнопку с номером.",
    "expense": "\U0001F4C9 Расход",
    "income": "\U0001F4C8 Доход",
    "finance_type_q": "\U0001F4B0 Что добавляем?",
    "finance_amount_q": "\U0001F4B5 Введи сумму:",
    "finance_desc_q": "\U0001F4DD Описание (или /skip):",
    "finance_category_q": "\U0001F4C2 Категория:",
    "finance_invalid": "\u274C Введи число, например: 500",
    "finance_saved": "\u2705 Записано!\n\n{balance}",
    "cats": ["\U0001F354 Еда", "\U0001F68C Транспорт", "\U0001F3B6 Развлечения", "\U0001F3E0 ЖКХ", "\u2764\uFE0F Здоровье", "\U0001F4DD Прочее"],
    "mood_prompt": "\U0001F60A Оцени настроение от 1 до 10:",
    "mood_comment_q": "\U0001F4DD Комментарий (или /skip):",
    "mood_saved": "\u2705 Настроение записано: {score}/10",
    "mood_error": "\u274C Сегодняшняя дата не найдена в Excel!",
    "mood_invalid": "\u274C От 1 до 10!",
    "mood_not_number": "\u274C Введи число от 1 до 10",
    "back": "\U0001F519 Назад",
    "today_header": "{date}\n\n",
    "today_progress": "{bar} {pct:.0f}%\n\nВыполнено: {done}/{total}\n\n",
    "habit_marked": "\u2705",
    "habit_empty": "\u2B1C",
    "week_title": "\U0001F4C5 Неделя:\n\n",
    "week_item": "{name}: {count}/7\n",
    "balance_fmt": "\U0001F4B8 Баланс: {value:.0f} руб",
    "balance_not_found": "\u274C Баланс не найден",
    "help_text": (
        "\u2753 Команды бота:\n\n"
        "\U0001F4CA Сегодня — прогресс на сегодня\n"
        "\U0001F4C5 Неделя — отчёт за 7 дней\n"
        "\u2705 Привычка — отметить привычку\n"
        "\U0001F4B0 Финансы — добавить расход/доход\n"
        "\U0001F60A Настроение — записать оценку дня\n"
        "\U0001F4B8 Баланс — текущий баланс\n"
        "\U0001F916 AI-анализ — анализ от AI\n"
        "\U0001F525 Мотивация — мотивация от AI\n"
        "\U0001F3AE Профиль — XP, уровень, streak\n"
        "\U0001F3C6 Ачивки — достижения\n"
        "\U0001F4CB Квесты — ежедневные задания\n"
        "\U0001F3EA Магазин — купить награды за монеты\n"
        "\U0001F3C5 Лидерборд — рейтинг игроков\n"
        "\u2699\uFE0F Управление — настройки\n"
        "\u2753 Помощь — эта справка\n\n"
        "Бот обновляет Excel-файл автоматически!"
    ),
    "ai_thinking": "\U0001F914 Думаю... (до 30 сек)",
    "ai_result": "\U0001F916 AI-анализ:\n\n{result}",
    "ai_error": "\u274C Ошибка AI: {error}\n\n\U0001F4A1 Подсказка: запусти Ollama (localhost:11434) или укажи OPENAI_API_KEY в .env",
    "ai_motivation_prefix": "",
    "profile_error": "\u274C Ошибка профиля: {error}",
    "quests_title": "\U0001F4CB Ежедневные квесты:\n\n",
    "quest_item": "{icon} {title}: {progress}/{needed} [{xp} XP, {coins} монет]\n",
    "quest_done": "\u2705 {title} — {desc}",
    "shop_title": "\U0001F3EA Магазин наград:\n\nМонет: {coins}\n\n",
    "shop_item": "{icon} {name} — {price} монет\n{description}\n",
    "shop_bought": "\u2705 Куплено: {item}! Осталось монет: {coins_left}",
    "shop_error": "\u274C {error}",
    "leaderboard_title": "\U0001F3C5 Лидерборд по XP:\n\n",
    "leaderboard_item": "{rank}. {user} — {xp} XP (ур. {level})\n",
    "streak_title": "\U0001F525 Лидерборд по Streak:\n\n",
    "streak_item": "{rank}. {user} — {streak} дней (рекорд: {best})\n",
    "no_data": "\u274C Нет данных",
    "user_registered": "\u2705 Пользователь зарегистрирован!",
}

HABIT_MARK = "V"


class PlannerDB:
    def __init__(self, filepath):
        self.filepath = filepath
        self.wb = None
        self._load()

    def _load(self):
        if not Path(self.filepath).exists():
            logger.warning(f"File not found, creating empty: {self.filepath}")
            self._create_empty()
            return
        self.wb = load_workbook(self.filepath)
        self.ws = self.wb.active
        logger.info(f"Excel loaded: {self.filepath}")

    def _create_empty(self):
        self.wb = Workbook()
        self.ws = self.wb.active
        self.ws.title = "Планер"
        self.ws.cell(row=1, column=1, value="Привычка")
        for d in range(1, 32):
            self.ws.cell(row=2, column=d + 1, value=d)
        for i, name in enumerate(["Зарядка", "Чтение", "Медитация", "Вода 2л"]):
            self.ws.cell(row=3 + i, column=1, value=name)
        self.ws.cell(row=27, column=1, value="БАЛАНС")
        self.ws.cell(row=27, column=2, value=0)
        self.ws.cell(row=111, column=1, value="Дата")
        self.ws.cell(row=111, column=2, value="Оценка")
        self.ws.cell(row=111, column=3, value="Комментарий")
        self._save()
        logger.info(f"Empty Excel created: {self.filepath}")

    def _save(self):
        self.wb.save(self.filepath)
        logger.info("Excel saved")

    def get_habits(self):
        habits = []
        for row in range(3, 20):
            name = self.ws.cell(row=row, column=1).value
            if name and name != "ИТОГО В ДЕНЬ":
                habits.append({"row": row, "name": name})
            else:
                break
        return habits

    def mark_habit(self, habit_row, day, value=HABIT_MARK):
        col = day + 1
        self.ws.cell(row=habit_row, column=col, value=value)
        self._save()
        logger.info(f"Habit marked at row {habit_row}, day {day}")

    def get_today_progress(self):
        habits = self.get_habits()
        if not habits:
            return T["no_habits"]
        col = datetime.now().day + 1
        done = sum(1 for h in habits
                   if self.ws.cell(row=h["row"], column=col).value == HABIT_MARK)
        total = len(habits)
        pct = done / total * 100 if total else 0
        bar_filled = int(pct / 10)
        bar = "|" * bar_filled + "." * (10 - bar_filled)
        text = T["today_header"].format(date=date.today().strftime('%d.%m.%Y'))
        text += T["today_progress"].format(bar=bar, pct=pct, done=done, total=total)
        for h in habits:
            marked = self.ws.cell(row=h["row"], column=col).value == HABIT_MARK
            mark = T["habit_marked"] if marked else T["habit_empty"]
            text += f"{mark} {h['name']}\n"
        return text

    def add_finance(self, amount, category, description="", is_income=False):
        for row in range(15, 200):
            if not self.ws.cell(row=row, column=1).value:
                self.ws.cell(row=row, column=1, value=date.today())
                self.ws.cell(row=row, column=1).number_format = "DD.MM.YYYY"
                self.ws.cell(row=row, column=2, value=category)
                self.ws.cell(row=row, column=3, value=description)
                if is_income:
                    self.ws.cell(row=row, column=4, value=amount)
                else:
                    self.ws.cell(row=row, column=5, value=amount)
                self._save()
                return row
        return None

    def set_mood(self, score, comment=""):
        today = date.today()
        for row in range(111, 142):
            cell_date = self.ws.cell(row=row, column=1).value
            if cell_date is None:
                continue
            if hasattr(cell_date, 'date'):
                cell_date = cell_date.date()
            if cell_date == today:
                self.ws.cell(row=row, column=2, value=score)
                self.ws.cell(row=row, column=3, value=comment)
                self._save()
                return True
        return False

    def get_balance(self):
        for row in range(27, 32):
            label = self.ws.cell(row=row, column=1).value
            if label and "БАЛАНС" in str(label):
                value = self.ws.cell(row=row, column=2).value
                if isinstance(value, (int, float)):
                    return T["balance_fmt"].format(value=value)
                return f"Баланс: {value}"
        return T["balance_not_found"]


def get_or_create_user(telegram_id: int, username: str = "") -> Optional[int]:
    try:
        from db.session import get_session
        from db.models import User
        session = get_session()
        if not session:
            logger.warning(f"DB unavailable, using guest mode for {telegram_id}")
            return None
        try:
            user = session.query(User).filter_by(telegram_id=telegram_id).first()
            if user:
                if username and user.username != username:
                    user.username = username
                    session.commit()
                return user.id
            user = User(telegram_id=telegram_id, username=username)
            session.add(user)
            session.commit()
            logger.info(f"New user registered: {telegram_id} ({username})")

            from gamification.engine import GameEngine
            GameEngine(telegram_id, storage="gamification/stats.json")

            from gamification.quests import assign_daily_quests
            assign_daily_quests(user.id)
            return user.id
        finally:
            session.close()
    except Exception as e:
        logger.error(f"User registration error: {e}")
        return None


def update_quests_for_user(telegram_id: int):
    try:
        from db.session import get_session
        from db.models import User
        session = get_session()
        if not session:
            return
        try:
            user = session.query(User).filter_by(telegram_id=telegram_id).first()
            if user:
                from gamification.quests import assign_daily_quests, update_quest_progress
                assign_daily_quests(user.id)
                update_quest_progress(user.id)
        finally:
            session.close()
    except Exception as e:
        logger.error(f"Quest update error: {e}")


db = PlannerDB(EXCEL_FILE)
logger.info(f"DB initialized: {EXCEL_FILE}")


async def start(update, context):
    user = update.effective_user
    get_or_create_user(user.id, user.username or user.first_name)
    update_quests_for_user(user.id)

    keyboard = [
        [KeyboardButton(T["btn_today"]), KeyboardButton(T["btn_week"])],
        [KeyboardButton(T["btn_habit"]), KeyboardButton(T["btn_finance"])],
        [KeyboardButton(T["btn_mood"]), KeyboardButton(T["btn_balance"])],
        [KeyboardButton(T["btn_ai"]), KeyboardButton(T["btn_motivate"])],
        [KeyboardButton(T["btn_profile"]), KeyboardButton(T["btn_achievements"])],
        [KeyboardButton(T["btn_quests"]), KeyboardButton(T["btn_shop"])],
        [KeyboardButton(T["btn_leaderboard"]), KeyboardButton(T["btn_manage"])],
        [KeyboardButton(T["btn_help"])],
    ]
    await update.message.reply_text(
        T["greeting"],
        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )


async def today_cmd(update, context):
    if not db:
        await update.message.reply_text(T["excel_missing"])
        return
    text = db.get_today_progress()
    await update.message.reply_text(text)


async def week_cmd(update, context):
    if not db:
        await update.message.reply_text(T["excel_missing"])
        return
    habits = db.get_habits()
    today_day = datetime.now().day
    text = T["week_title"]
    for h in habits:
        count = 0
        for d in range(max(1, today_day - 6), today_day + 1):
            if db.ws.cell(row=h["row"], column=d + 1).value == HABIT_MARK:
                count += 1
        text += T["week_item"].format(name=h['name'], count=count)
    await update.message.reply_text(text)


async def balance_cmd(update, context):
    if not db:
        await update.message.reply_text(T["excel_missing"])
        return
    await update.message.reply_text(db.get_balance())


async def habit_start(update, context):
    if not db:
        await update.message.reply_text(T["excel_missing"])
        return ConversationHandler.END
    habits = db.get_habits()
    if not habits:
        try:
            from bot.habits_crud import get_user_id as get_pg_user_id, get_habits as get_pg_habits
            uid = get_pg_user_id(update.effective_user.id)
            if uid:
                pg_h = get_pg_habits(uid)
                for i, h in enumerate(pg_h):
                    db.ws.cell(row=3 + i, column=1, value=h.name)
                db._save()
                habits = db.get_habits()
        except Exception as e:
            logger.warning(f"Failed to sync habits from PG: {e}")
    keyboard = [[KeyboardButton(f"{i+1}. {h['name']}")] for i, h in enumerate(habits)]
    keyboard.append([KeyboardButton(T["back"])])
    context.user_data["habits"] = habits
    await update.message.reply_text(
        T["choose_habit"],
        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )
    return HABIT_MENU


async def habit_selected(update, context):
    text = update.message.text
    if text == T["back"]:
        await start(update, context)
        return ConversationHandler.END
    try:
        idx = int(text.split(".")[0]) - 1
        habits = context.user_data.get("habits", [])
        if 0 <= idx < len(habits):
            habit = habits[idx]
            db.mark_habit(habit["row"], datetime.now().day, HABIT_MARK)

            user = update.effective_user
            try:
                from gamification.engine import GameEngine
                engine = GameEngine(user.id, storage="gamification/stats.json")
                result = engine.on_habit()
                msg = T["habit_done"].format(name=habit['name'])
                msg += f"\n\n+{result['xp_gained']} XP"
                if result["level_up"]:
                    msg += f"\nLEVEL UP! -> {result['level_name']}"
                new = result.get("new_achievements", [])
                if new:
                    msg += "\n\nНовые ачивки:"
                    for a in new:
                        msg += f"\n{a['icon']} {a['name']}"
                await update.message.reply_text(msg)

                update_quests_for_user(user.id)
            except ImportError:
                await update.message.reply_text(
                    T["habit_done"].format(name=habit['name'])
                )

            await today_cmd(update, context)
    except (ValueError, IndexError):
        await update.message.reply_text(T["habit_invalid"])
    await start(update, context)
    return ConversationHandler.END


async def finance_start(update, context):
    if not db:
        await update.message.reply_text(T["excel_missing"])
        return ConversationHandler.END
    keyboard = [
        [KeyboardButton(T["expense"]), KeyboardButton(T["income"])],
        [KeyboardButton(T["back"])],
    ]
    await update.message.reply_text(
        T["finance_type_q"],
        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )
    return 2


async def finance_type(update, context):
    text = update.message.text
    if text == T["back"]:
        await start(update, context)
        return ConversationHandler.END
    context.user_data["is_income"] = T["income"] in text
    await update.message.reply_text(
        T["finance_amount_q"],
        reply_markup=ReplyKeyboardMarkup(
            [[KeyboardButton(T["back"])]], resize_keyboard=True
        )
    )
    return 3


async def finance_amount(update, context):
    text = update.message.text
    if text == T["back"]:
        await start(update, context)
        return ConversationHandler.END
    try:
        amount = float(text.replace(",", ".").replace(" ", ""))
        context.user_data["amount"] = amount
        await update.message.reply_text(T["finance_desc_q"])
        return 4
    except ValueError:
        await update.message.reply_text(T["finance_invalid"])
        return 3


async def finance_desc(update, context):
    text = update.message.text
    if text == T["back"]:
        await start(update, context)
        return ConversationHandler.END
    if text == "/skip":
        text = ""
    context.user_data["desc"] = text
    cats = T["cats"]
    keyboard = [[KeyboardButton(c)] for c in cats]
    keyboard.append([KeyboardButton(T["back"])])
    await update.message.reply_text(
        T["finance_category_q"],
        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )
    return 5


async def finance_category(update, context):
    text = update.message.text
    if text == T["back"]:
        await start(update, context)
        return ConversationHandler.END
    db.add_finance(
        amount=context.user_data["amount"],
        category=text,
        description=context.user_data.get("desc", ""),
        is_income=context.user_data.get("is_income", False)
    )

    user = update.effective_user
    try:
        from gamification.engine import GameEngine
        engine = GameEngine(user.id, storage="gamification/stats.json")
        engine.on_finance()
        update_quests_for_user(user.id)
    except ImportError:
        pass

    await update.message.reply_text(
        T["finance_saved"].format(balance=db.get_balance())
    )
    await start(update, context)
    return ConversationHandler.END


async def mood_start(update, context):
    if not db:
        await update.message.reply_text(T["excel_missing"])
        return ConversationHandler.END
    keyboard = [
        [KeyboardButton(str(i)) for i in range(1, 6)],
        [KeyboardButton(str(i)) for i in range(6, 11)],
        [KeyboardButton(T["back"])]
    ]
    await update.message.reply_text(
        T["mood_prompt"],
        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )
    return 6


async def mood_score(update, context):
    text = update.message.text
    if text == T["back"]:
        await start(update, context)
        return ConversationHandler.END
    try:
        score = int(text)
        if 1 <= score <= 10:
            context.user_data["mood_score"] = score
            await update.message.reply_text(T["mood_comment_q"])
            return 7
        else:
            await update.message.reply_text(T["mood_invalid"])
            return 6
    except ValueError:
        await update.message.reply_text(T["mood_not_number"])
        return 6


async def mood_comment(update, context):
    text = update.message.text
    if text == T["back"]:
        await start(update, context)
        return ConversationHandler.END
    if text == "/skip":
        text = ""
    score = context.user_data["mood_score"]
    ok = db.set_mood(score, text)

    user = update.effective_user
    try:
        from gamification.engine import GameEngine
        engine = GameEngine(user.id, storage="gamification/stats.json")
        engine.on_mood()
        update_quests_for_user(user.id)
    except ImportError:
        pass

    if ok:
        emoji = "OK" if score >= 8 else "GOOD" if score >= 5 else "LOW"
        await update.message.reply_text(
            T["mood_saved"].format(emoji=emoji, score=score)
        )
    else:
        await update.message.reply_text(T["mood_error"])
    await start(update, context)
    return ConversationHandler.END


async def ai_analyze(update, context):
    await update.message.reply_text(T["ai_thinking"])
    try:
        from ai.assistant import AIAssistant
        assistant = AIAssistant(EXCEL_FILE)
        result = assistant.analyze()
        if len(result) > 4000:
            result = result[:4000] + "..."
        await update.message.reply_text(T["ai_result"].format(result=result))
    except Exception as e:
        err = str(e)
        if "Connection refused" in err or "Max retries" in err:
            msg = ("\u274C AI-ассистент недоступен.\n\n"
                   "\U0001F4A1 Настройка:\n"
                   "1. Запусти Ollama: ollama serve\n"
                   "2. Или укажи OPENAI_API_KEY в .env\n"
                   "3. Потом попробуй снова")
        else:
            msg = T["ai_error"].format(error=err)
        await update.message.reply_text(msg)


async def ai_motivate(update, context):
    try:
        from ai.assistant import AIAssistant
        assistant = AIAssistant(EXCEL_FILE)
        result = assistant.motivate()
        await update.message.reply_text(T["ai_motivation_prefix"] + result)
    except Exception as e:
        await update.message.reply_text(T["ai_error"].format(error=str(e)))


async def game_profile(update, context):
    try:
        from gamification.engine import GameEngine
        user = update.effective_user
        engine = GameEngine(user.id, storage="gamification/stats.json")
        await update.message.reply_text(
            engine.render_profile()
        )
    except Exception as e:
        await update.message.reply_text(T["profile_error"].format(error=str(e)))


async def game_achievements(update, context):
    try:
        from gamification.engine import GameEngine
        user = update.effective_user
        engine = GameEngine(user.id, storage="gamification/stats.json")
        await update.message.reply_text(
            engine.render_achievements()
        )
    except Exception as e:
        await update.message.reply_text(f"Error: {e}")


async def game_quests(update, context):
    try:
        user = update.effective_user
        user_id = get_or_create_user(user.id, user.username or user.first_name)
        if not user_id:
            await update.message.reply_text(
                "\u274C Квесты доступны только при подключении к PostgreSQL.\n"
                "Запусти базу данных и попробуй снова."
            )
            return

        from gamification.quests import assign_daily_quests, get_active_quests, update_quest_progress
        assign_daily_quests(user_id)
        update_quest_progress(user_id)
        quests = get_active_quests(user_id)

        if not quests:
            text = T["quests_title"] + "Na segodnya kvestov net!"
        else:
            text = T["quests_title"]
            for q in quests:
                icon = "V" if q["completed"] else "."
                text += T["quest_item"].format(
                    icon=icon, title=q["title"],
                    progress=q["progress"], needed=q["needed"],
                    xp=q["xp_reward"], coins=q["coins_reward"]
                )
        await update.message.reply_text(text)
    except Exception as e:
        await update.message.reply_text(f"Error: {e}")


async def game_shop(update, context):
    try:
        from gamification.shop import get_shop_items, seed_shop
        seed_shop()
        items = get_shop_items()
        user = update.effective_user

        from gamification.engine import GameEngine
        engine = GameEngine(user.id, storage="gamification/stats.json")
        coins = engine.stats.coins

        text = T["shop_title"].format(coins=coins)
        for item in items:
            text += f"{item['icon']} {item['name']} - {item['price']} coins\n"
            text += f"   {item['description']}\n"

        text += "\nКупить: /buy ID"
        await update.message.reply_text(text)
    except Exception as e:
        await update.message.reply_text(f"Error: {e}")


async def game_leaderboard(update, context):
    try:
        from gamification.leaderboard import get_xp_leaderboard
        board = get_xp_leaderboard(limit=10)

        if not board:
            await update.message.reply_text(
                "\U0001F3C5 Лидерборд пока пуст.\n\n"
                "\u274C База данных (PostgreSQL) не доступна или нет пользователей.\n"
                "Запусти PostgreSQL или подожди, пока появятся участники."
            )
            return

        text = T["leaderboard_title"]
        for entry in board:
            text += T["leaderboard_item"].format(
                rank=entry["rank"], user=entry["username"],
                xp=entry["xp"], level=entry["level"]
            )

        from gamification.leaderboard import get_streak_leaderboard
        text += "\n" + T["streak_title"]
        streaks = get_streak_leaderboard(limit=5)
        for entry in streaks:
            text += T["streak_item"].format(
                rank=entry["rank"], user=entry["username"],
                streak=entry["streak"], best=entry["best_streak"]
            )

        await update.message.reply_text(text)
    except Exception as e:
        await update.message.reply_text(f"Error: {e}")


async def buy_cmd(update, context):
    try:
        if not context.args:
            await update.message.reply_text("Использование: /buy ID")
            return
        item_id = int(context.args[0])
        user = update.effective_user
        user_db_id = get_or_create_user(user.id, user.username or user.first_name)
        if not user_db_id:
            await update.message.reply_text("Error loading user")
            return

        from gamification.shop import buy_item
        result = buy_item(user_db_id, item_id)
        if result["success"]:
            await update.message.reply_text(
                T["shop_bought"].format(
                    item=result["item"], coins_left=result["coins_left"]
                )
            )
        else:
            await update.message.reply_text(
                T["shop_error"].format(error=result["error"])
            )
    except (ValueError, IndexError):
        await update.message.reply_text("Неверный ID. Посмотри /shop")
    except Exception as e:
        await update.message.reply_text(f"Error: {e}")


async def manage_menu(update, context):
    keyboard = [
        [KeyboardButton("Цели"), KeyboardButton("Привычки"), KeyboardButton("Категории")],
        [KeyboardButton("Напоминания"), KeyboardButton("Google Календарь"), KeyboardButton("Настройки")],
        [KeyboardButton("Группы")],
        [KeyboardButton(T["back"])],
    ]
    await update.message.reply_text(
        "\u2699\uFE0F Управление планером:",
        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )


async def manage_back(update, context):
    await start(update, context)


async def help_cmd(update, context):
    await update.message.reply_text(T["help_text"])


def main():
    if not BOT_TOKEN:
        print("=" * 50)
        print("ERROR: BOT_TOKEN not set")
        print("Create bot: @BotFather -> /newbot")
        print("Add to .env: BOT_TOKEN=...")
        print("=" * 50)
        return

    app = Application.builder().token(BOT_TOKEN).build()

    habit_handler = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex(f"^{T['btn_habit']}$"), habit_start)],
        states={HABIT_MENU: [MessageHandler(filters.TEXT & ~filters.COMMAND, habit_selected)]},
        fallbacks=[CommandHandler("start", start)],
    )

    finance_handler = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex(f"^{T['btn_finance']}$"), finance_start)],
        states={
            2: [MessageHandler(filters.TEXT & ~filters.COMMAND, finance_type)],
            3: [MessageHandler(filters.TEXT & ~filters.COMMAND, finance_amount)],
            4: [MessageHandler(filters.TEXT & ~filters.COMMAND, finance_desc)],
            5: [MessageHandler(filters.TEXT & ~filters.COMMAND, finance_category)],
        },
        fallbacks=[CommandHandler("start", start)],
    )

    mood_handler = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex(f"^{T['btn_mood']}$"), mood_start)],
        states={
            6: [MessageHandler(filters.TEXT & ~filters.COMMAND, mood_score)],
            7: [MessageHandler(filters.TEXT & ~filters.COMMAND, mood_comment)],
        },
        fallbacks=[CommandHandler("start", start)],
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("buy", buy_cmd))
    app.add_handler(habit_handler)
    app.add_handler(finance_handler)
    app.add_handler(mood_handler)
    app.add_handler(MessageHandler(filters.Regex(f"^{T['btn_today']}$"), today_cmd))
    app.add_handler(MessageHandler(filters.Regex(f"^{T['btn_week']}$"), week_cmd))
    app.add_handler(MessageHandler(filters.Regex(f"^{T['btn_balance']}$"), balance_cmd))
    app.add_handler(MessageHandler(filters.Regex(f"^{T['btn_ai']}$"), ai_analyze))
    app.add_handler(MessageHandler(filters.Regex(f"^{T['btn_motivate']}$"), ai_motivate))
    app.add_handler(MessageHandler(filters.Regex(f"^{T['btn_profile']}$"), game_profile))
    app.add_handler(MessageHandler(filters.Regex(f"^{T['btn_achievements']}$"), game_achievements))
    app.add_handler(MessageHandler(filters.Regex(f"^{T['btn_quests']}$"), game_quests))
    app.add_handler(MessageHandler(filters.Regex(f"^{T['btn_shop']}$"), game_shop))
    app.add_handler(MessageHandler(filters.Regex(f"^{T['btn_leaderboard']}$"), game_leaderboard))
    app.add_handler(MessageHandler(filters.Regex(f"^{T['btn_help']}$"), help_cmd))

    app.add_handler(goals_handler)
    app.add_handler(habits_crud_handler)
    app.add_handler(categories_handler)
    app.add_handler(settings_handler)
    app.add_handler(reminders_handler)
    app.add_handler(gcal_handler)
    app.add_handler(groups_handler)
    app.add_handler(MessageHandler(filters.Regex(f"^{T['btn_manage']}$"), manage_menu))
    app.add_handler(MessageHandler(filters.Regex(f"^{T['back']}$"), manage_back))

    import threading, json
    from http.server import HTTPServer, BaseHTTPRequestHandler

    class HealthHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/health":
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "ok", "excel": EXCEL_FILE}).encode())
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, *a):
            pass

    port = int(os.getenv("PORT", "8080"))
    hs = HTTPServer(("0.0.0.0", port), HealthHandler)
    t = threading.Thread(target=hs.serve_forever, daemon=True)
    t.start()
    logger.info(f"Health server on port {port}")

    logger.info("Bot started!")
    print("=" * 50)
    print("Bot launched!")
    print(f"Health: http://localhost:{port}/health")
    print("Open Telegram -> find bot -> /start")
    print("=" * 50)
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
