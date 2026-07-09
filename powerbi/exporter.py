"""Export planner data to CSV/Excel for Power BI."""
import csv
import io
import logging
from datetime import datetime, date
from pathlib import Path
from typing import Optional
from openpyxl import load_workbook

logger = logging.getLogger(__name__)


class PowerBiExporter:
    def __init__(self, excel_path: str):
        self.excel_path = Path(excel_path)
        self.wb = None
        self.ws = None
        self._load()

    def _load(self):
        if not self.excel_path.exists():
            raise FileNotFoundError(f"Excel not found: {self.excel_path}")
        self.wb = load_workbook(self.excel_path)
        self.ws = self.wb.active

    # ─── Habits export ──────────────────────────────────
    def export_habits_csv(self) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Привычка", "День", "Месяц", "Год", "Выполнено"])

        month = datetime.now().month
        year = datetime.now().year

        for row in range(3, 20):
            name = self.ws.cell(row=row, column=1).value
            if not name or name == "ИТОГО В ДЕНЬ":
                break
            for day in range(1, 32):
                col = day + 1
                val = self.ws.cell(row=row, column=col).value
                marked = str(val).strip().upper() == "V" if val else False
                writer.writerow([name, day, month, year, "Yes" if marked else "No"])

        return output.getvalue()

    # ─── Finance export ─────────────────────────────────
    def export_finance_csv(self) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Дата", "Категория", "Описание", "Доход", "Расход"])

        for row in range(15, 200):
            cell_date = self.ws.cell(row=row, column=1).value
            category = self.ws.cell(row=row, column=2).value
            if not cell_date and not category:
                break
            if isinstance(cell_date, datetime):
                row_date = cell_date.strftime("%Y-%m-%d")
            elif isinstance(cell_date, date):
                row_date = cell_date.isoformat()
            else:
                row_date = str(cell_date) if cell_date else ""
            description = self.ws.cell(row=row, column=3).value or ""
            income = self.ws.cell(row=row, column=4).value or 0
            expense = self.ws.cell(row=row, column=5).value or 0
            writer.writerow([row_date, category or "", description, income, expense])

        return output.getvalue()

    # ─── Mood export ────────────────────────────────────
    def export_mood_csv(self) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Дата", "Оценка", "Комментарий"])

        for row in range(111, 142):
            cell_date = self.ws.cell(row=row, column=1).value
            score = self.ws.cell(row=row, column=2).value
            if cell_date is None:
                continue
            if isinstance(cell_date, datetime):
                row_date = cell_date.strftime("%Y-%m-%d")
            elif isinstance(cell_date, date):
                row_date = cell_date.isoformat()
            else:
                row_date = str(cell_date)
            comment = self.ws.cell(row=row, column=3).value or ""
            writer.writerow([row_date, score or "", comment])

        return output.getvalue()

    # ─── Full export (save files) ───────────────────────
    def export_all(self, output_dir: str = "powerbi/export"):
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)

        habits_csv = self.export_habits_csv()
        (out_path / "habits.csv").write_text(habits_csv, encoding="utf-8-sig")
        logger.info(f"Exported habits.csv ({len(habits_csv)} bytes)")

        finance_csv = self.export_finance_csv()
        (out_path / "finance.csv").write_text(finance_csv, encoding="utf-8-sig")
        logger.info(f"Exported finance.csv ({len(finance_csv)} bytes)")

        mood_csv = self.export_mood_csv()
        (out_path / "mood.csv").write_text(mood_csv, encoding="utf-8-sig")
        logger.info(f"Exported mood.csv ({len(mood_csv)} bytes)")

        return str(out_path)

    # ─── Gamification export ────────────────────────────
    def export_gamification_csv(self, stats_file: str = "gamification/stats.json") -> str:
        import json
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["UserID", "XP", "Level", "Coins", "Streak",
                         "BestStreak", "Habits", "Finance", "Mood"])

        path = Path(stats_file)
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            for uid, stats in data.items():
                writer.writerow([
                    uid, stats.get("xp", 0), stats.get("level", 1),
                    stats.get("coins", 0), stats.get("current_streak", 0),
                    stats.get("best_streak", 0), stats.get("total_habits", 0),
                    stats.get("total_finance", 0), stats.get("total_mood", 0),
                ])
        return output.getvalue()
