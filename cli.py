"""CLI для генерации планера."""
import argparse
import json
import sys
from pathlib import Path

from config import PlannerConfig, Habit, Goal, Category
from core import PlannerBuilder


def load_config_from_json(path: Path) -> PlannerConfig:
    data = json.loads(path.read_text(encoding="utf-8"))
    cfg = PlannerConfig(
        year=data.get("year", 2026),
        month=data.get("month", 7),
        filename=data.get("filename", ""),
        title=data.get("title", "Планер"),
        currency=data.get("currency", "₽"),
        habits=[Habit(**h) for h in data.get("habits", [])],
        goals=[Goal(**g) for g in data.get("goals", [])],
        categories=[Category(**c) for c in data.get("categories", [])],
    )
    return cfg


def save_template(path: Path):
    """Создаёт шаблон JSON для редактирования."""
    cfg = PlannerConfig()
    path.write_text(json.dumps(cfg.to_dict(), ensure_ascii=False, indent=2),
                    encoding="utf-8")
    print(f"[OK] Шаблон сохранён: {path}")


def main():
    parser = argparse.ArgumentParser(
        description="Генератор Excel-планера",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры:
  %(prog)s --year 2026 --month 8
  %(prog)s --config my_planner.json
  %(prog)s --template my_template.json
  %(prog)s --year 2026 --month 7 --protected --password secret
        """
    )
    parser.add_argument("--year", type=int, help="Год (например 2026)")
    parser.add_argument("--month", type=int, help="Месяц (1-12)")
    parser.add_argument("--config", type=Path, help="Путь к JSON-конфигу")
    parser.add_argument("--template", type=Path, help="Создать шаблон JSON-конфига")
    parser.add_argument("--output", "-o", type=Path, help="Путь к выходному .xlsx")
    parser.add_argument("--protected", action="store_true", help="Защитить лист")
    parser.add_argument("--password", type=str, default="",
                        help="Пароль для защиты")

    args = parser.parse_args()

    if args.template:
        save_template(args.template)
        return 0

    # Загрузка конфигурации
    if args.config:
        cfg = load_config_from_json(args.config)
        if args.year:
            cfg.year = args.year
        if args.month:
            cfg.month = args.month
    else:
        if not (args.year and args.month):
            print("[ERROR] Укажи --year и --month или --config", file=sys.stderr)
            return 1
        cfg = PlannerConfig(year=args.year, month=args.month)

    if args.output:
        cfg.filename = str(args.output)

    # Генерация
    builder = PlannerBuilder(cfg)
    out = builder.save(protected=args.protected)

    print(f"[OK] Планер создан: {out}")
    print(f"Месяц: {cfg.year}-{cfg.month:02d} ({cfg.days_in_month} дней)")
    print(f"Привычек: {len(cfg.habits)}")
    print(f"Целей: {len(cfg.goals)}")
    if args.protected:
        print(f"[Protected] Лист защищён" + (f" паролем: {args.password}" if args.password else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
