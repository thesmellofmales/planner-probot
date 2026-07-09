"""Стили ячеек. Меняешь тут — меняется весь дизайн."""
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import CellIsRule, FormulaRule, ColorScaleRule
from openpyxl.utils import get_column_letter


# === Палитра ===
COLORS = {
    "primary": "2F5496",      # основной синий
    "secondary": "4472C4",    # светло-синий
    "light": "D6E4F0",        # очень светлый
    "success": "006100",      # зелёный
    "warning": "C65911",      # оранжевый
    "danger": "9C0006",       # красный
    "gold": "FFD966",         # золотой
}

# === Шрифты ===
FONT_SECTION = Font(bold=True, color="FFFFFF", size=12, name="Calibri")
FONT_HEADER = Font(bold=True, color="FFFFFF", size=11, name="Calibri")
FONT_BOLD = Font(bold=True, name="Calibri")
FONT_DASHBOARD = Font(bold=True, size=16, color=COLORS["primary"], name="Calibri")
FONT_MONO = Font(name="Consolas", size=10, color=COLORS["primary"])

# === Заливки ===
FILL_SECTION = PatternFill("solid", fgColor=COLORS["primary"])
FILL_HEADER = PatternFill("solid", fgColor=COLORS["secondary"])
FILL_LIGHT = PatternFill("solid", fgColor=COLORS["light"])
FILL_GOLD = PatternFill("solid", fgColor=COLORS["gold"])

# === Границы ===
THIN = Side(style='thin', color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
BORDER_THICK = Border(
    left=Side(style='medium'), right=Side(style='medium'),
    top=Side(style='medium'), bottom=Side(style='medium')
)

# === Выравнивание ===
ALIGN_CENTER = Alignment(horizontal='center', vertical='center')
ALIGN_LEFT = Alignment(horizontal='left', vertical='center', indent=1)


# === Условное форматирование ===
def add_conditional_formatting(ws, cell_range: str):
    """✓ зелёный фон, ✗ красный."""
    ws.conditional_formatting.add(
        cell_range,
        CellIsRule(
            operator='equal', formula=['"✓"'],
            fill=PatternFill("solid", fgColor="C6EFCE"),
            font=Font(color="006100", bold=True)
        )
    )
    ws.conditional_formatting.add(
        cell_range,
        CellIsRule(
            operator='equal', formula=['"✗"'],
            fill=PatternFill("solid", fgColor="FFC7CE"),
            font=Font(color="9C0006", bold=True)
        )
    )
    # пустая ячейка — слегка серый
    ws.conditional_formatting.add(
        cell_range,
        FormulaRule(
            formula=[f'LEN({cell_range.split(":")[0]})=0'],
            fill=PatternFill("solid", fgColor="FAFAFA")
        )
    )


def add_data_bars(ws, cell_range: str, color: str = "638EC6"):
    """Цветовые полоски (data bars) — для визуализации прогресса."""
    from openpyxl.formatting.rule import DataBarRule
    ws.conditional_formatting.add(
        cell_range,
        DataBarRule(start_type='num', start_value=0,
                    end_type='num', end_value=1, color=color)
    )


def add_color_scale(ws, cell_range: str):
    """Тепловая карта: красный → жёлтый → зелёный."""
    ws.conditional_formatting.add(
        cell_range,
        ColorScaleRule(
            start_type='num', start_value=0, start_color="F8696B",
            mid_type='num', mid_value=5, mid_color="FFEB84",
            end_type='num', end_value=10, end_color="63BE7B"
        )
    )
