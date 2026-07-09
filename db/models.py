"""SQLAlchemy models for Planner Pro."""
from datetime import datetime, date
from sqlalchemy import (Column, Integer, String, Float, Boolean, DateTime,
                        Date, JSON, ForeignKey, Text, create_engine, UniqueConstraint)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

Base = declarative_base()


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, autoincrement=True)
    telegram_id = Column(Integer, unique=True, nullable=False, index=True)
    username = Column(String(128), default="")
    is_shared = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    game_stats = relationship("GameStats", uselist=False, back_populates="user")
    habits = relationship("HabitDay", back_populates="user")
    finances = relationship("FinanceRecord", back_populates="user")
    moods = relationship("MoodRecord", back_populates="user")
    purchases = relationship("Purchase", back_populates="user")
    daily_quests = relationship("DailyQuest", back_populates="user")
    goals = relationship("Goal", foreign_keys="Goal.user_id", lazy="joined")
    settings = relationship("PlannerSettings", uselist=False, lazy="joined")
    reminders = relationship("Reminder", lazy="joined")


class Habit(Base):
    __tablename__ = "habits"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    name = Column(String(128), nullable=False)
    multiplier = Column(Integer, default=100)
    reminder_time = Column(String(8), nullable=True)
    reminder_days = Column(JSON, nullable=True)
    is_shared = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", foreign_keys=[user_id], lazy="joined")


class HabitDay(Base):
    __tablename__ = "habit_days"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    habit_id = Column(Integer, ForeignKey("habits.id"), nullable=True)
    name = Column(String(128), nullable=False)
    multiplier = Column(Integer, default=100)
    day = Column(Integer, nullable=False)
    month = Column(Integer, nullable=False)
    year = Column(Integer, nullable=False)
    marked = Column(Boolean, default=False)

    user = relationship("User", back_populates="habits")

    __table_args__ = (
        UniqueConstraint("user_id", "name", "day", "month", "year",
                         name="uq_habit_per_day"),
    )


class Goal(Base):
    __tablename__ = "goals"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    name = Column(String(128), nullable=False)
    base_amount = Column(Float, default=0)
    current_amount = Column(Float, default=0)
    habit_id = Column(Integer, ForeignKey("habits.id"), nullable=True)
    deadline = Column(Date, nullable=True)
    reminder_before_days = Column(Integer, default=1)
    is_shared = Column(Boolean, default=False)
    completed = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", foreign_keys=[user_id], lazy="joined")
    habit = relationship("Habit", foreign_keys=[habit_id], lazy="joined")


class Category(Base):
    __tablename__ = "categories"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    name = Column(String(128), nullable=False)
    monthly_limit = Column(Float, default=0)
    icon = Column(String(32), default="")

    user = relationship("User", foreign_keys=[user_id], lazy="joined")


class PlannerSettings(Base):
    __tablename__ = "planner_settings"
    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    currency = Column(String(8), default="руб")
    planner_name = Column(String(128), default="Планер")
    timezone = Column(String(64), default="Europe/Moscow")
    morning_reminder_time = Column(String(8), default="09:00")
    evening_reminder_time = Column(String(8), default="20:00")
    reminder_enabled = Column(Boolean, default=True)

    user = relationship("User", foreign_keys=[user_id], lazy="joined")


class Reminder(Base):
    __tablename__ = "reminders"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    reminder_type = Column(String(32), nullable=False)
    ref_id = Column(Integer, nullable=True)
    title = Column(String(128), nullable=False)
    message = Column(Text, default="")
    schedule_type = Column(String(16), nullable=False)
    fixed_time = Column(String(8), nullable=True)
    interval_minutes = Column(Integer, nullable=True)
    deadline_days_before = Column(Integer, nullable=True)
    enabled = Column(Boolean, default=True)
    last_fired = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", foreign_keys=[user_id], lazy="joined")


class FinanceRecord(Base):
    __tablename__ = "finance_records"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    date = Column(Date, nullable=False, default=date.today)
    category = Column(String(128), nullable=False)
    description = Column(Text, default="")
    amount = Column(Float, nullable=False)
    is_income = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="finances")


class MoodRecord(Base):
    __tablename__ = "mood_records"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    date = Column(Date, nullable=False, default=date.today)
    score = Column(Integer, nullable=False)
    comment = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="moods")

    __table_args__ = (
        UniqueConstraint("user_id", "date", name="uq_mood_per_day"),
    )


class GameStats(Base):
    __tablename__ = "game_stats"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    xp = Column(Integer, default=0)
    level = Column(Integer, default=1)
    coins = Column(Integer, default=0)
    total_habits = Column(Integer, default=0)
    current_streak = Column(Integer, default=0)
    best_streak = Column(Integer, default=0)
    total_finance = Column(Integer, default=0)
    total_mood = Column(Integer, default=0)
    last_active_date = Column(Date, default=date.today)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="game_stats")


class Achievement(Base):
    __tablename__ = "achievements"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    ach_id = Column(String(64), nullable=False)
    unlocked_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("user_id", "ach_id", name="uq_achievement"),
    )


class ShopItem(Base):
    __tablename__ = "shop_items"
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(128), nullable=False)
    description = Column(Text, default="")
    price = Column(Integer, nullable=False)
    icon = Column(String(32), default="🎁")
    available = Column(Boolean, default=True)


class Purchase(Base):
    __tablename__ = "purchases"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    item_id = Column(Integer, ForeignKey("shop_items.id"), nullable=False)
    purchased_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="purchases")
    item = relationship("ShopItem")


class DailyQuest(Base):
    __tablename__ = "daily_quests"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    quest_id = Column(String(64), nullable=False)
    title = Column(String(128), nullable=False)
    description = Column(Text, default="")
    xp_reward = Column(Integer, default=20)
    coins_reward = Column(Integer, default=0)
    condition_type = Column(String(64), nullable=False)
    condition_value = Column(Integer, default=1)
    progress = Column(Integer, default=0)
    completed = Column(Boolean, default=False)
    date = Column(Date, nullable=False, default=date.today)

    user = relationship("User", back_populates="daily_quests")

    __table_args__ = (
        UniqueConstraint("user_id", "quest_id", "date", name="uq_daily_quest"),
    )


class Group(Base):
    __tablename__ = "groups"
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(128), nullable=False)
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    creator = relationship("User", foreign_keys=[created_by_user_id], lazy="joined")
    members = relationship("GroupMember", back_populates="group", lazy="joined")


class GroupMember(Base):
    __tablename__ = "group_members"
    id = Column(Integer, primary_key=True, autoincrement=True)
    group_id = Column(Integer, ForeignKey("groups.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    role = Column(String(16), default="member")
    joined_at = Column(DateTime, default=datetime.utcnow)

    group = relationship("Group", back_populates="members")
    user = relationship("User", foreign_keys=[user_id], lazy="joined")

    __table_args__ = (
        UniqueConstraint("group_id", "user_id", name="uq_group_member"),
    )


class SyncLog(Base):
    __tablename__ = "sync_log"
    id = Column(Integer, primary_key=True, autoincrement=True)
    direction = Column(String(16), nullable=False)
    table_name = Column(String(64), nullable=False)
    rows_synced = Column(Integer, default=0)
    synced_at = Column(DateTime, default=datetime.utcnow)


def init_db(database_url: str):
    engine = create_engine(database_url, pool_pre_ping=True)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    return Session, engine
