"""Daily quests system."""
import logging
import random
from datetime import date, datetime
from typing import List, Dict

from db.session import get_session
from db.models import DailyQuest, User, HabitDay, FinanceRecord, MoodRecord

logger = logging.getLogger(__name__)

QUEST_TEMPLATES = [
    {"quest_id": "early_bird", "title": "Ранняя пташка",
     "description": "Отметить 3 привычки до полудня",
     "xp_reward": 30, "coins_reward": 2,
     "condition_type": "habits_before_noon", "condition_value": 3},
    {"quest_id": "habit_master", "title": "Мастер привычек",
     "description": "Выполнить все привычки за день",
     "xp_reward": 50, "coins_reward": 3,
     "condition_type": "all_habits_done", "condition_value": 1},
    {"quest_id": "financier", "title": "Финансист",
     "description": "Записать 2 финансовые операции",
     "xp_reward": 20, "coins_reward": 1,
     "condition_type": "finance_count", "condition_value": 2},
    {"quest_id": "mood_tracker", "title": "В гармонии",
     "description": "Оценить своё настроение",
     "xp_reward": 15, "coins_reward": 1,
     "condition_type": "mood_recorded", "condition_value": 1},
    {"quest_id": "streak_keeper", "title": "Страж порядка",
     "description": "Не пропустить ни одной привычки 3 дня подряд",
     "xp_reward": 40, "coins_reward": 2,
     "condition_type": "streak_3", "condition_value": 3},
    {"quest_id": "collector", "title": "Коллекционер",
     "description": "Записать расходы в 3 разных категориях",
     "xp_reward": 25, "coins_reward": 1,
     "condition_type": "categories_3", "condition_value": 3},
    {"quest_id": "perfectionist", "title": "Перфекционист",
     "description": "Выполнить все задания дня",
     "xp_reward": 100, "coins_reward": 5,
     "condition_type": "all_quests_done", "condition_value": 1},
]


def assign_daily_quests(user_id: int, count: int = 3):
    """Assign random daily quests for a user."""
    session = get_session()
    if not session:
        return
    try:
        today = date.today()
        existing = session.query(DailyQuest).filter_by(
            user_id=user_id, date=today
        ).count()
        if existing > 0:
            logger.info(f"User {user_id} already has quests for {today}")
            return
        templates = random.sample(QUEST_TEMPLATES, min(count, len(QUEST_TEMPLATES)))
        for t in templates:
            quest = DailyQuest(
                user_id=user_id, date=today,
                quest_id=t["quest_id"], title=t["title"],
                description=t["description"],
                xp_reward=t["xp_reward"], coins_reward=t["coins_reward"],
                condition_type=t["condition_type"],
                condition_value=t["condition_value"],
                progress=0, completed=False
            )
            session.add(quest)
        session.commit()
        logger.info(f"Assigned {len(templates)} quests to user {user_id}")
    finally:
        session.close()


def update_quest_progress(user_id: int):
    """Check and update quest progress for a user."""
    session = get_session()
    if not session:
        return []
    try:
        today = date.today()
        quests = session.query(DailyQuest).filter_by(
            user_id=user_id, date=today, completed=False
        ).all()
        if not quests:
            return []

        habits_today = session.query(HabitDay).filter_by(
            user_id=user_id, day=today.day,
            month=today.month, year=today.year
        ).all()
        total_habits = len(habits_today)
        done_habits = sum(1 for h in habits_today if h.marked)
        finance_count = session.query(FinanceRecord).filter_by(
            user_id=user_id
        ).filter(
            FinanceRecord.date == today
        ).count()
        mood = session.query(MoodRecord).filter_by(
            user_id=user_id, date=today
        ).first()
        streak = _get_streak(session, user_id)

        from gamification.engine import GameEngine

        completed_ids = []
        for quest in quests:
            condition = quest.condition_type
            needed = quest.condition_value
            progress = 0

            if condition == "habits_before_noon":
                progress = done_habits if datetime.now().hour < 12 else 0
            elif condition == "all_habits_done":
                progress = 1 if total_habits > 0 and done_habits >= total_habits else 0
            elif condition == "finance_count":
                progress = finance_count
            elif condition == "mood_recorded":
                progress = 1 if mood else 0
            elif condition == "streak_3":
                progress = streak
            elif condition == "categories_3":
                cats = session.query(FinanceRecord.category).filter_by(
                    user_id=user_id
                ).filter(
                    FinanceRecord.date == today
                ).distinct().count()
                progress = cats
            elif condition == "all_quests_done":
                other_done = sum(
                    1 for q in quests if q.id != quest.id and q.completed
                )
                progress = 1 if other_done >= len(quests) - 1 else 0

            quest.progress = min(progress, needed)
            if progress >= needed and not quest.completed:
                quest.completed = True
                engine = GameEngine(user_id, storage="gamification/stats.json")
                engine.add_xp(quest.xp_reward, f"Квест: {quest.title}")
                if quest.coins_reward:
                    engine.stats.coins += quest.coins_reward
                    engine._save()
                completed_ids.append(quest.quest_id)
                logger.info(f"Quest '{quest.title}' completed for user {user_id}")

        session.commit()
        return completed_ids
    finally:
        session.close()


def get_active_quests(user_id: int) -> List[Dict]:
    session = get_session()
    if not session:
        return []
    try:
        today = date.today()
        quests = session.query(DailyQuest).filter_by(
            user_id=user_id, date=today
        ).all()
        return [
            {
                "id": q.quest_id,
                "title": q.title,
                "description": q.description,
                "progress": q.progress,
                "needed": q.condition_value,
                "completed": q.completed,
                "xp_reward": q.xp_reward,
                "coins_reward": q.coins_reward,
            }
            for q in quests
        ]
    finally:
        session.close()


def _get_streak(session, user_id: int) -> int:
    from gamification.engine import GameEngine
    try:
        engine = GameEngine(user_id, storage="gamification/stats.json")
        return engine.stats.current_streak
    except Exception:
        return 0
