"""Two-way synchronisation: PostgreSQL <-> Excel."""
import logging
from datetime import datetime, date
from pathlib import Path
from typing import Optional
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session as DBSession

from db.models import SyncLog, HabitDay, FinanceRecord, MoodRecord, User

logger = logging.getLogger(__name__)


class SyncEngine:
    def __init__(self, db_session: DBSession, excel_path: str):
        self.db = db_session
        self.excel_path = Path(excel_path)
        self.wb = None
        self.ws = None

    def _load_excel(self):
        if not self.excel_path.exists():
            raise FileNotFoundError(f"Excel not found: {self.excel_path}")
        self.wb = load_workbook(self.excel_path)
        self.ws = self.wb.active

    def _save_excel(self):
        self.wb.save(self.excel_path)

    def _log_sync(self, direction: str, table: str, rows: int):
        log = SyncLog(direction=direction, table_name=table, rows_synced=rows)
        self.db.add(log)
        self.db.commit()

    # ─── Habit sync ──────────────────────────────────────
    def excel_habits_to_db(self, user_id: int, year: int, month: int):
        self._load_excel()
        habits = []
        for row in range(3, 20):
            name = self.ws.cell(row=row, column=1).value
            if not name or name == "ИТОГО В ДЕНЬ":
                break
            for day in range(1, 32):
                col = day + 1
                cell_val = self.ws.cell(row=row, column=col).value
                marked = str(cell_val).strip().upper() == "V" if cell_val else False
                existing = self.db.query(HabitDay).filter_by(
                    user_id=user_id, name=name, day=day,
                    month=month, year=year
                ).first()
                if existing:
                    if existing.marked != marked:
                        existing.marked = marked
                else:
                    self.db.add(HabitDay(
                        user_id=user_id, name=name,
                        multiplier=100, day=day,
                        month=month, year=year, marked=marked
                    ))
        self.db.commit()
        self._log_sync("excel->db", "habit_days", 0)
        logger.info(f"Habits synced from Excel for user {user_id}")

    def db_habits_to_excel(self, user_id: int, year: int, month: int):
        self._load_excel()
        habit_names = self.db.query(HabitDay.name).filter_by(
            user_id=user_id, month=month, year=year
        ).distinct().all()
        for idx, (name,) in enumerate(habit_names):
            row = 3 + idx
            self.ws.cell(row=row, column=1, value=name)
            days = self.db.query(HabitDay).filter_by(
                user_id=user_id, name=name, month=month, year=year
            ).all()
            for d in days:
                col = d.day + 1
                self.ws.cell(row=row, column=col,
                             value="V" if d.marked else "")
        self._save_excel()
        self._log_sync("db->excel", "habit_days", len(habit_names))
        logger.info(f"Habits synced to Excel for user {user_id}")

    # ─── Finance sync ────────────────────────────────────
    def excel_finance_to_db(self, user_id: int):
        self._load_excel()
        first_data_row = None
        for row in range(15, 200):
            val = self.ws.cell(row=row, column=1).value
            if val or self.ws.cell(row=row, column=2).value:
                if first_data_row is None:
                    first_data_row = row
            else:
                if first_data_row is not None:
                    last_row = row - 1
                    break
        else:
            return

        for row in range(first_data_row, last_row + 1):
            cell_date = self.ws.cell(row=row, column=1).value
            if isinstance(cell_date, datetime):
                row_date = cell_date.date()
            elif isinstance(cell_date, date):
                row_date = cell_date
            else:
                continue
            category = self.ws.cell(row=row, column=2).value or ""
            description = self.ws.cell(row=row, column=3).value or ""
            income = self.ws.cell(row=row, column=4).value
            expense = self.ws.cell(row=row, column=5).value
            amount = float(income or 0) if income else float(expense or 0)
            is_income = bool(income)
            existing = self.db.query(FinanceRecord).filter_by(
                user_id=user_id, date=row_date,
                category=category, amount=amount, is_income=is_income
            ).first()
            if not existing:
                self.db.add(FinanceRecord(
                    user_id=user_id, date=row_date,
                    category=category, description=description,
                    amount=amount, is_income=is_income
                ))
        self.db.commit()
        self._log_sync("excel->db", "finance_records", 0)
        logger.info(f"Finance synced from Excel for user {user_id}")

    def db_finance_to_excel(self, user_id: int):
        self._load_excel()
        records = self.db.query(FinanceRecord).filter_by(
            user_id=user_id
        ).order_by(FinanceRecord.date).all()
        row = 15
        for rec in records:
            self.ws.cell(row=row, column=1, value=rec.date)
            self.ws.cell(row=row, column=1).number_format = "DD.MM.YYYY"
            self.ws.cell(row=row, column=2, value=rec.category)
            self.ws.cell(row=row, column=3, value=rec.description)
            if rec.is_income:
                self.ws.cell(row=row, column=4, value=rec.amount)
            else:
                self.ws.cell(row=row, column=5, value=rec.amount)
            row += 1
        self._save_excel()
        self._log_sync("db->excel", "finance_records", len(records))

    # ─── Mood sync ───────────────────────────────────────
    def excel_mood_to_db(self, user_id: int):
        self._load_excel()
        for row in range(111, 142):
            cell_date = self.ws.cell(row=row, column=1).value
            score = self.ws.cell(row=row, column=2).value
            if cell_date is None or score is None:
                continue
            if isinstance(cell_date, datetime):
                row_date = cell_date.date()
            elif isinstance(cell_date, date):
                row_date = cell_date
            else:
                continue
            comment = self.ws.cell(row=row, column=3).value or ""
            existing = self.db.query(MoodRecord).filter_by(
                user_id=user_id, date=row_date
            ).first()
            if existing:
                if existing.score != score:
                    existing.score = score
                    existing.comment = comment
            else:
                self.db.add(MoodRecord(
                    user_id=user_id, date=row_date,
                    score=int(score), comment=comment
                ))
        self.db.commit()
        self._log_sync("excel->db", "mood_records", 0)

    def db_mood_to_excel(self, user_id: int):
        self._load_excel()
        records = self.db.query(MoodRecord).filter_by(
            user_id=user_id
        ).order_by(MoodRecord.date).all()
        for i, rec in enumerate(records):
            row = 111 + i
            self.ws.cell(row=row, column=1, value=rec.date)
            self.ws.cell(row=row, column=1).number_format = "DD.MM"
            self.ws.cell(row=row, column=2, value=rec.score)
            self.ws.cell(row=row, column=3, value=rec.comment)
        self._save_excel()
        self._log_sync("db->excel", "mood_records", len(records))

    # ─── Full sync ───────────────────────────────────────
    def sync_all(self, user_id: int, year: int, month: int):
        self.excel_habits_to_db(user_id, year, month)
        self.excel_finance_to_db(user_id)
        self.excel_mood_to_db(user_id)
        self.db_habits_to_excel(user_id, year, month)
        self.db_finance_to_excel(user_id)
        self.db_mood_to_excel(user_id)
        logger.info(f"Full sync completed for user {user_id}")
