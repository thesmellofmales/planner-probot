"""WebSocket client for multi-user sync."""
import asyncio
import json
import logging
from typing import Optional, Callable

import websockets

logger = logging.getLogger(__name__)


class SyncClient:
    def __init__(self, uri: str = "ws://localhost:8765", user_id: int = 0):
        self.uri = uri
        self.user_id = user_id
        self.ws: Optional[websockets.WebSocketClientProtocol] = None
        self._on_message: Optional[Callable] = None
        self._running = False

    def on_message(self, callback: Callable):
        self._on_message = callback

    async def connect(self):
        self.ws = await websockets.connect(self.uri)
        await self.ws.send(json.dumps({"user_id": self.user_id}))
        self._running = True
        logger.info(f"Connected to {self.uri} as user {self.user_id}")
        asyncio.create_task(self._listen())

    async def _listen(self):
        while self._running and self.ws:
            try:
                raw = await self.ws.recv()
                data = json.loads(raw)
                if self._on_message:
                    await self._on_message(data)
            except websockets.exceptions.ConnectionClosed:
                logger.warning("Connection closed, reconnecting...")
                await self.reconnect()
                break
            except Exception as e:
                logger.error(f"Listen error: {e}")

    async def send(self, data: dict):
        if self.ws:
            await self.ws.send(json.dumps(data, ensure_ascii=False))

    async def sync_habit(self, name: str, day: int, month: int, year: int,
                         marked: bool, multiplier: int = 100):
        await self.send({
            "action": "sync_habit",
            "name": name, "day": day, "month": month,
            "year": year, "marked": marked, "multiplier": multiplier
        })

    async def sync_finance(self, date_str: str, category: str, description: str,
                           amount: float, is_income: bool):
        await self.send({
            "action": "sync_finance",
            "record": {
                "date": date_str, "category": category,
                "description": description, "amount": amount,
                "is_income": is_income
            }
        })

    async def sync_mood(self, date_str: str, score: int, comment: str = ""):
        await self.send({
            "action": "sync_mood",
            "record": {
                "date": date_str, "score": score, "comment": comment
            }
        })

    async def ping(self):
        await self.send({"action": "ping"})

    async def reconnect(self):
        await self.disconnect()
        await asyncio.sleep(2)
        await self.connect()

    async def disconnect(self):
        self._running = False
        if self.ws:
            await self.ws.close()
            self.ws = None
