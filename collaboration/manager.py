"""Collaboration manager — coordinates multi-user sessions."""
import asyncio
import logging
import threading
from typing import Optional, Dict, List
from datetime import date, datetime

from collaboration.server import start_server, broadcast_to_user
from collaboration.client import SyncClient
from db.session import get_session
from db.models import User, HabitDay, FinanceRecord, MoodRecord
from db.sync import SyncEngine

logger = logging.getLogger(__name__)


class CollaborationManager:
    def __init__(self, excel_path: str, ws_host: str = "localhost", ws_port: int = 8765):
        self.excel_path = excel_path
        self.ws_host = ws_host
        self.ws_port = ws_port
        self._server_thread: Optional[threading.Thread] = None
        self._running = False
        self._clients: Dict[int, SyncClient] = {}

    def start_server(self):
        """Start WebSocket server in background thread."""
        def _run():
            asyncio.run(start_server(self.ws_host, self.ws_port))

        self._server_thread = threading.Thread(target=_run, daemon=True)
        self._server_thread.start()
        self._running = True
        logger.info(f"Collaboration server started on {self.ws_host}:{self.ws_port}")

    def stop_server(self):
        self._running = False
        logger.info("Collaboration server stopped")

    async def connect_user(self, user_id: int) -> bool:
        """Connect a user to the sync network."""
        if user_id in self._clients:
            return True
        client = SyncClient(
            uri=f"ws://{self.ws_host}:{self.ws_port}",
            user_id=user_id
        )
        try:
            await client.connect()
            self._clients[user_id] = client
            logger.info(f"User {user_id} connected to sync network")
            return True
        except Exception as e:
            logger.error(f"User {user_id} connection failed: {e}")
            return False

    async def disconnect_user(self, user_id: int):
        if user_id in self._clients:
            await self._clients[user_id].disconnect()
            del self._clients[user_id]
            logger.info(f"User {user_id} disconnected from sync network")

    async def sync_habit(self, user_id: int, name: str, day: int,
                         month: int, year: int, marked: bool):
        if user_id in self._clients:
            await self._clients[user_id].sync_habit(
                name, day, month, year, marked
            )

        session = get_session()
        try:
            sync = SyncEngine(session, self.excel_path)
            sync.db_habits_to_excel(user_id, year, month)
        finally:
            session.close()

    async def sync_finance(self, user_id: int, date_str: str, category: str,
                           description: str, amount: float, is_income: bool):
        if user_id in self._clients:
            await self._clients[user_id].sync_finance(
                date_str, category, description, amount, is_income
            )

        session = get_session()
        try:
            sync = SyncEngine(session, self.excel_path)
            sync.db_finance_to_excel(user_id)
        finally:
            session.close()

    async def sync_mood(self, user_id: int, date_str: str, score: int, comment: str):
        if user_id in self._clients:
            await self._clients[user_id].sync_mood(date_str, score, comment)

        session = get_session()
        try:
            sync = SyncEngine(session, self.excel_path)
            sync.db_mood_to_excel(user_id)
        finally:
            session.close()

    async def sync_all(self, user_id: int):
        """Full sync for user."""
        session = get_session()
        try:
            sync = SyncEngine(session, self.excel_path)
            now = datetime.now()
            sync.sync_all(user_id, now.year, now.month)
        finally:
            session.close()

    def get_shared_data(self) -> Dict:
        """Get data shared between users (categories, goals)."""
        session = get_session()
        try:
            finance_users = session.query(FinanceRecord.user_id).distinct().all()
            categories = set()
            for (uid,) in finance_users:
                user_cats = session.query(FinanceRecord.category).filter_by(
                    user_id=uid
                ).distinct().all()
                for (cat,) in user_cats:
                    categories.add(cat)
            return {"shared_categories": sorted(categories)}
        finally:
            session.close()
