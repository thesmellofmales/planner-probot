"""Конфигурация планера. Меняешь здесь — генерируется новый файл."""
from dataclasses import dataclass, field
from typing import List, Tuple
from datetime import date
import calendar


@dataclass
class Habit:
    name: str
    multiplier: int = 100  # бонус ₽ за выполнение в день


@dataclass
class Goal:
    name: str
    base: int
    habit_index: int  # индекс привычки для бонуса (0-based)


@dataclass
class Category:
    name: str
    limit: int = 0


@dataclass
class HabitSummary:
    bonus_rub_per_checkbox: int  # сумма бонуса за галочку привычки

    def get_bonus_total(self, checkboxes_count: int) -> int:
        return checkboxes_count * self.bonus_rub_per_checkbox


@dataclass
class PlannerConfig:
    year: int = 2026
    month: int = 7
    habits: List[Habit] = field(default_factory=lambda: [
        Habit("Зарядка", 100),
        Habit("Чтение 30 мин", 150),
        Habit("Вода 2л", 50),
        Habit("Медитация", 200),
        Habit("Без соцсетей до 12:00", 100),
        Habit("Прогулка 10к шагов", 150),
        Habit("Сон до 23:00", 100),
    ])
    goals: List[Goal] = field(default_factory=lambda: [
        Goal("Накопить на ноутбук", 50000, 0),
        Goal("Отпуск", 30000, 1),
        Goal("Подушка безопасности", 100000, 2),
    ])
    categories: List[Category] = field(default_factory=lambda: [
        Category("Еда", 20000),
        Category("Транспорт", 5000),
        Category("Развлечения", 10000),
        Category("ЖКХ", 15000),
        Category("Здоровье", 8000),
        Category("Прочее", 5000),
    ])
    filename: str = ""
    title: str = "Планер"
    currency: str = "₽"
    timezone: str = "Europe/Moscow"

    def __post_init__(self):
        self.days_in_month = calendar.monthrange(self.year, self.month)[1]
        if not self.filename:
            month_name = date(self.year, self.month, 1).strftime("%B")
            self.filename = f"Планер_{month_name}_{self.year}.xlsx"

    @property
    def month_dates(self) -> List[date]:
        return [date(self.year, self.month, d) for d in range(1, self.days_in_month + 1)]

    def to_dict(self) -> dict:
        """Для сохранения в JSON/YAML."""
        return {
            "year": self.year,
            "month": self.month,
            "filename": self.filename,
            "title": self.title,
            "currency": self.currency,
            "habits": [{"name": h.name, "multiplier": h.multiplier} for h in self.habits],
            "goals": [{"name": g.name, "base": g.base, "habit_index": g.habit_index} for g in self.goals],
            "categories": [{"name": c.name, "limit": c.limit} for c in self.categories],
        }
