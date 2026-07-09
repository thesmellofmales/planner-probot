"""WebSocket server for real-time multi-user sync."""
import asyncio
import json
import logging
from datetime import datetime
from typing import Set, Dict

import websockets
from websockets.server import WebSocketServerProtocol

from db.session import get_session
from db.models import HabitDay, FinanceRecord, MoodRecord

logger = logging.getLogger(__name__)

clients: Dict[int, Set[WebSocketServerProtocol]] = {}
rooms: Dict[str, Set[WebSocketServerProtocol]] = {}


async def register(websocket: WebSocketServerProtocol, user_id: int):
    if user_id not in clients:
        clients[user_id] = set()
    clients[user_id].add(websocket)
    logger.info(f"User {user_id} connected ({len(clients[user_id])} sessions)")


async def unregister(websocket: WebSocketServerProtocol, user_id: int):
    if user_id in clients:
        clients[user_id].discard(websocket)
        if not clients[user_id]:
            del clients[user_id]
    logger.info(f"User {user_id} disconnected")


async def broadcast_to_user(user_id: int, message: dict):
    if user_id in clients:
        msg = json.dumps(message, ensure_ascii=False)
        dead = set()
        for ws in clients[user_id]:
            try:
                await ws.send(msg)
            except websockets.exceptions.ConnectionClosed:
                dead.add(ws)
        clients[user_id] -= dead


async def broadcast_to_room(room: str, message: dict, sender=None):
    if room in rooms:
        msg = json.dumps(message, ensure_ascii=False)
        dead = set()
        for ws in rooms[room]:
            if ws == sender:
                continue
            try:
                await ws.send(msg)
            except websockets.exceptions.ConnectionClosed:
                dead.add(ws)
        rooms[room] -= dead


async def handle_message(websocket: WebSocketServerProtocol, data: dict, user_id: int):
    action = data.get("action", "")

    if action == "sync_habit":
        name = data.get("name")
        day = data.get("day")
        month = data.get("month")
        year = data.get("year")
        marked = data.get("marked", False)

        session = get_session()
        try:
            habit = session.query(HabitDay).filter_by(
                user_id=user_id, name=name,
                day=day, month=month, year=year
            ).first()
            if habit:
                habit.marked = marked
                habit.name = name
            else:
                session.add(HabitDay(
                    user_id=user_id, name=name,
                    multiplier=data.get("multiplier", 100),
                    day=day, month=month, year=year, marked=marked
                ))
            session.commit()
        finally:
            session.close()

        await broadcast_to_user(user_id, {
            "type": "habit_updated",
            "data": data
        })

    elif action == "sync_finance":
        rec = data.get("record", {})
        session = get_session()
        try:
            session.add(FinanceRecord(
                user_id=user_id,
                date=datetime.strptime(rec.get("date"), "%Y-%m-%d").date(),
                category=rec.get("category", ""),
                description=rec.get("description", ""),
                amount=float(rec.get("amount", 0)),
                is_income=rec.get("is_income", False)
            ))
            session.commit()
        finally:
            session.close()

        await broadcast_to_user(user_id, {
            "type": "finance_updated",
            "data": rec
        })

    elif action == "sync_mood":
        rec = data.get("record", {})
        session = get_session()
        try:
            mood_date = datetime.strptime(rec.get("date"), "%Y-%m-%d").date()
            existing = session.query(MoodRecord).filter_by(
                user_id=user_id, date=mood_date
            ).first()
            if existing:
                existing.score = int(rec.get("score", 5))
                existing.comment = rec.get("comment", "")
            else:
                session.add(MoodRecord(
                    user_id=user_id, date=mood_date,
                    score=int(rec.get("score", 5)),
                    comment=rec.get("comment", "")
                ))
            session.commit()
        finally:
            session.close()

        await broadcast_to_user(user_id, {
            "type": "mood_updated",
            "data": rec
        })

    elif action == "ping":
        await websocket.send(json.dumps({"type": "pong"}))


async def handler(websocket: WebSocketServerProtocol):
    user_id = None
    try:
        async for raw in websocket:
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                continue

            if "user_id" in data and user_id is None:
                user_id = int(data["user_id"])
                await register(websocket, user_id)
                continue

            if user_id:
                await handle_message(websocket, data, user_id)
    finally:
        if user_id:
            await unregister(websocket, user_id)


async def start_server(host: str = "localhost", port: int = 8765):
    logger.info(f"WebSocket server starting on {host}:{port}")
    async with websockets.serve(handler, host, port):
        await asyncio.Future()


def run(host="localhost", port=8765):
    asyncio.run(start_server(host, port))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run()
