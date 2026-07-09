"""Reward shop — spend coins on items."""
import logging
from typing import List, Dict

from db.session import get_session
from db.models import ShopItem, Purchase, User

logger = logging.getLogger(__name__)

DEFAULT_SHOP_ITEMS = [
    {"name": "Золотая иконка", "description": "Иконка профиля: золотой кубок",
     "price": 100, "icon": "🏆"},
    {"name": "Тёмная тема", "description": "Тёмная тема для бота",
     "price": 200, "icon": "🌙"},
    {"name": "Кастомный статус", "description": "Свой статус в профиле",
     "price": 150, "icon": "💎"},
    {"name": "Удвоение XP (1 день)", "description": "Все XP x2 на 24 часа",
     "price": 300, "icon": "⚡"},
    {"name": "Секретный скин", "description": "Редкий скин для профиля",
     "price": 500, "icon": "🌟"},
    {"name": "VIP-поддержка", "description": "Приоритетная поддержка 7 дней",
     "price": 1000, "icon": "👑"},
]


def seed_shop():
    """Populate default shop items if empty."""
    session = get_session()
    if not session:
        return
    try:
        count = session.query(ShopItem).count()
        if count > 0:
            return
        for item in DEFAULT_SHOP_ITEMS:
            session.add(ShopItem(**item))
        session.commit()
        logger.info(f"Shop seeded with {len(DEFAULT_SHOP_ITEMS)} items")
    finally:
        session.close()


def get_shop_items() -> List[Dict]:
    session = get_session()
    if not session:
        return []
    try:
        items = session.query(ShopItem).filter_by(available=True).all()
        return [
            {"id": i.id, "name": i.name, "description": i.description,
             "price": i.price, "icon": i.icon}
            for i in items
        ]
    finally:
        session.close()


def buy_item(user_id: int, item_id: int) -> Dict:
    session = get_session()
    if not session:
        return {"success": False, "error": "Database unavailable. Start PostgreSQL first."}
    try:
        user = session.query(User).filter_by(id=user_id).first()
        if not user:
            return {"success": False, "error": "User not found"}

        from gamification.engine import GameEngine
        engine = GameEngine(user.telegram_id, storage="gamification/stats.json")
        item = session.query(ShopItem).filter_by(id=item_id, available=True).first()
        if not item:
            return {"success": False, "error": "Item not found"}

        if engine.stats.coins < item.price:
            return {"success": False, "error": "Not enough coins",
                    "coins": engine.stats.coins, "price": item.price}

        existing = session.query(Purchase).filter_by(
            user_id=user_id, item_id=item_id
        ).first()
        if existing:
            return {"success": False, "error": "Already owned"}

        engine.stats.coins -= item.price
        engine._save()
        session.add(Purchase(user_id=user_id, item_id=item_id))
        session.commit()
        logger.info(f"User {user_id} bought '{item.name}' for {item.price} coins")
        return {"success": True, "item": item.name, "coins_left": engine.stats.coins}
    finally:
        session.close()


def get_inventory(user_id: int) -> List[Dict]:
    session = get_session()
    if not session:
        return []
    try:
        purchases = session.query(Purchase).filter_by(user_id=user_id).all()
        items = []
        for p in purchases:
            item = session.query(ShopItem).filter_by(id=p.item_id).first()
            if item:
                items.append({
                    "name": item.name, "icon": item.icon,
                    "description": item.description,
                    "purchased_at": p.purchased_at.isoformat()
                })
        return items
    finally:
        session.close()
