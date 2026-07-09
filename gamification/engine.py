# -*- coding: utf-8 -*-
"""Система геймификации: XP, уровни, достижения."""
import json
import logging
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import List, Dict

logger = logging.getLogger(__name__)

LEVELS = [
    (0, "🌱 Новичок"),
    (50, "🌿 Ученик"),
    (150, "🌳 Практик"),
    (300, "⚡ Энтузиаст"),
    (600, "🔥 Мастер"),
    (1000, "💎 Эксперт"),
    (2000, "🏆 Чемпион"),
    (5000, "👑 Легенда"),
]

ACHIEVEMENTS = [
    ("first_step", "Первый шаг", "Отметил первую привычку", "👣", 10),
    ("habit_10", "Десятка", "10 привычек выполнено", "🔟", 30),
    ("habit_50", "Полсотни", "50 привычек выполнено", "🎯", 100),
    ("habit_100", "Сотня!", "100 привычек выполнено", "💯", 200),
    ("streak_3", "Тройка", "3 дня streak", "🔥", 50),
    ("streak_7", "Неделя", "7 дней streak", "🔥🔥", 100),
    ("streak_30", "Месяц", "30 дней streak", "🔥🔥🔥", 500),
    ("finance_pro", "Финансист", "Записал 10 операций", "💰", 50),
    ("mood_5", "Эмоциональный", "Записал 5 оценок настроения", "😊", 50),
]


@dataclass
class UserStats:
    user_id: str
    xp: int = 0
    level: int = 1
    coins: int = 0
    total_habits: int = 0
    current_streak: int = 0
    best_streak: int = 0
    total_finance: int = 0
    total_mood: int = 0
    achievements: List[str] = field(default_factory=list)


class GameEngine:
    def __init__(self, user_id, storage="gamification/stats.json"):
        self.user_id = str(user_id)
        self.storage = Path(storage)
        self.storage.parent.mkdir(exist_ok=True)
        self.stats = self._load()

    def _load(self):
        if not self.storage.exists():
            return UserStats(user_id=self.user_id)
        try:
            data = json.loads(self.storage.read_text(encoding="utf-8"))
            return UserStats(**data.get(self.user_id, {"user_id": self.user_id}))
        except Exception as e:
            logger.error(f"Load error: {e}")
            return UserStats(user_id=self.user_id)

    def _save(self):
        if self.storage.exists():
            data = json.loads(self.storage.read_text(encoding="utf-8"))
        else:
            data = {}
        data[self.user_id] = asdict(self.stats)
        self.storage.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )

    def _level_for(self, xp):
        for i, (threshold, _) in enumerate(LEVELS):
            if xp < threshold:
                return i
        return len(LEVELS)

    def _name_for(self, level):
        if 1 <= level <= len(LEVELS):
            return LEVELS[level - 1][1]
        return "🌟 Бог"

    def add_xp(self, amount, reason=""):
        old_level = self.stats.level
        self.stats.xp += amount
        self.stats.coins += amount // 2
        new_level = self._level_for(self.stats.xp)
        leveled_up = new_level > old_level
        self.stats.level = new_level
        self._save()
        return {
            "xp_gained": amount,
            "total_xp": self.stats.xp,
            "level": new_level,
            "level_up": leveled_up,
            "level_name": self._name_for(new_level),
            "reason": reason
        }

    def on_habit(self):
        self.stats.total_habits += 1
        result = self.add_xp(10, "Привычка выполнена")
        self.stats.current_streak += 1
        if self.stats.current_streak > self.stats.best_streak:
            self.stats.best_streak = self.stats.current_streak
        self._save()
        new_achievements = self._check_achievements()
        result["new_achievements"] = new_achievements
        return result

    def on_finance(self):
        self.stats.total_finance += 1
        return self.add_xp(5, "Запись финансов")

    def on_mood(self):
        self.stats.total_mood += 1
        return self.add_xp(5, "Запись настроения")

    def _check_achievements(self):
        new_achievements = []
        for ach_id, name, desc, icon, xp_reward in ACHIEVEMENTS:
            if ach_id in self.stats.achievements:
                continue
            if self._meets_condition(ach_id):
                self.stats.achievements.append(ach_id)
                self.add_xp(xp_reward, f"Ачивка: {name}")
                new_achievements.append({
                    "id": ach_id, "name": name,
                    "description": desc, "icon": icon, "xp": xp_reward
                })
        return new_achievements

    def _meets_condition(self, ach_id):
        s = self.stats
        conditions = {
            "first_step": s.total_habits >= 1,
            "habit_10": s.total_habits >= 10,
            "habit_50": s.total_habits >= 50,
            "habit_100": s.total_habits >= 100,
            "streak_3": s.current_streak >= 3,
            "streak_7": s.current_streak >= 7,
            "streak_30": s.current_streak >= 30,
            "finance_pro": s.total_finance >= 10,
            "mood_5": s.total_mood >= 5,
        }
        return conditions.get(ach_id, False)

    def get_profile(self):
        current_lvl = self.stats.level
        if current_lvl >= len(LEVELS):
            progress_pct = 100
            next_xp = 0
        else:
            cur = LEVELS[current_lvl - 1][0]
            nxt = LEVELS[current_lvl][0]
            progress_pct = (self.stats.xp - cur) / (nxt - cur) * 100
            next_xp = nxt - self.stats.xp
        return {
            "level": self.stats.level,
            "level_name": self._name_for(self.stats.level),
            "xp": self.stats.xp,
            "coins": self.stats.coins,
            "streak": self.stats.current_streak,
            "best_streak": self.stats.best_streak,
            "total_habits": self.stats.total_habits,
            "total_finance": self.stats.total_finance,
            "total_mood": self.stats.total_mood,
            "achievements_count": len(self.stats.achievements),
            "progress_pct": progress_pct,
            "next_xp": next_xp
        }

    def render_profile(self):
        p = self.get_profile()
        bar_filled = int(p["progress_pct"] / 10)
        bar = "█" * bar_filled + "░" * (10 - bar_filled)
        text = (
            f"\n🎮 *ПРОФИЛЬ ИГРОКА*\n\n"
            f"{p['level_name']} (Уровень {p['level']})\n\n"
            f"[{bar}] {p['progress_pct']:.0f}%\n"
            f"_До следующего: {p['next_xp']} XP_\n\n"
            f"💎 XP: {p['xp']:,}\n"
            f"🪙 Монеты: {p['coins']}\n"
            f"🔥 Streak: {p['streak']} дней (рекорд: {p['best_streak']})\n"
            f"✅ Привычек: {p['total_habits']}\n"
            f"💰 Финансов: {p['total_finance']}\n"
            f"😊 Настроений: {p['total_mood']}\n"
            f"🏆 Ачивок: {p['achievements_count']}\n"
        )
        return text.strip()

    def render_achievements(self):
        earned = self.stats.achievements
        text = "🏆 *ДОСТИЖЕНИЯ*\n\n"
        for ach_id, name, desc, icon, xp in ACHIEVEMENTS:
            if ach_id in earned:
                text += f"{icon} *{name}* ✅ +{xp} XP\n   _{desc}_\n"
            else:
                text += f"🔒 _{name}_\n   {desc}\n"
        return text
