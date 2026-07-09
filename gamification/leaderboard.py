"""Leaderboard — XP, streak, achievements comparison."""
import logging
from typing import List, Dict
from datetime import date, timedelta

from db.session import get_session
from db.models import User, GameStats, Achievement

logger = logging.getLogger(__name__)


def _get_user_ids(session) -> List[int]:
    return [u.id for u in session.query(User).all()]


def get_xp_leaderboard(limit: int = 10, period: str = "all") -> List[Dict]:
    session = get_session()
    if not session:
        return []
    try:
        stats = session.query(GameStats).order_by(GameStats.xp.desc()).limit(limit).all()
        result = []
        for rank, s in enumerate(stats, 1):
            user = session.query(User).filter_by(id=s.user_id).first()
            result.append({
                "rank": rank,
                "username": user.username if user else f"User#{s.user_id}",
                "xp": s.xp,
                "level": s.level,
                "coins": s.coins,
            })
        return result
    finally:
        session.close()


def get_streak_leaderboard(limit: int = 10) -> List[Dict]:
    session = get_session()
    if not session:
        return []
    try:
        stats = session.query(GameStats).order_by(
            GameStats.current_streak.desc()
        ).limit(limit).all()
        result = []
        for rank, s in enumerate(stats, 1):
            user = session.query(User).filter_by(id=s.user_id).first()
            result.append({
                "rank": rank,
                "username": user.username if user else f"User#{s.user_id}",
                "streak": s.current_streak,
                "best_streak": s.best_streak,
            })
        return result
    finally:
        session.close()


def get_achievement_leaderboard(limit: int = 10) -> List[Dict]:
    session = get_session()
    if not session:
        return []
    try:
        user_ids = _get_user_ids(session)
        standings = []
        for uid in user_ids:
            count = session.query(Achievement).filter_by(user_id=uid).count()
            user = session.query(User).filter_by(id=uid).first()
            standings.append({
                "username": user.username if user else f"User#{uid}",
                "achievements": count,
            })
        standings.sort(key=lambda x: x["achievements"], reverse=True)
        for rank, s in enumerate(standings[:limit], 1):
            s["rank"] = rank
        return standings[:limit]
    finally:
        session.close()


def get_weekly_xp_leaderboard(limit: int = 10) -> List[Dict]:
    session = get_session()
    if not session:
        return []
    try:
        week_ago = date.today() - timedelta(days=7)
        stats = session.query(GameStats).order_by(
            GameStats.xp.desc()
        ).limit(limit).all()
        result = []
        for rank, s in enumerate(stats, 1):
            user = session.query(User).filter_by(id=s.user_id).first()
            result.append({
                "rank": rank,
                "username": user.username if user else f"User#{s.user_id}",
                "xp": s.xp,
                "level": s.level,
            })
        return result
    finally:
        session.close()
