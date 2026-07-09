"""Ядро: строит Excel-планер по конфигу."""
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.chart import PieChart, LineChart, BarChart, Reference
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils.cell import column_index_from_string
from datetime import date

from config import PlannerConfig
from styles import (
    FONT_SECTION, FONT_HEADER, FONT_BOLD, FONT_DASHBOARD, FONT_MONO,
    FILL_SECTION, FILL_HEADER, FILL_LIGHT, FILL_GOLD,
    BORDER, ALIGN_CENTER, ALIGN_LEFT, COLORS,
    add_conditional_formatting, add_data_bars, add_color_scale,
)


# ═══════════════════════════════════════════════════════════════
# РОУТЫ БЛОКОВ (легко менять порядок)
# ═══════════════════════════════════════════════════════════════
BLOCKS = [
    "habits", "finance", "summary", "categories", "goals",
    "weekly", "mood", "dashboard", "progress_bars",
]


class PlannerBuilder:
    def __init__(self, config: PlannerConfig):
        self.cfg = config
        self.wb = Workbook()
        self.ws = self.wb.active
        self.ws.title = config.title
        self._row = 1  # текущая строка для автопозиционирования
        self.balance_row = None
        self.expense_total_row = None
        self.mood_avg_cell = None

    # ───────── helpers ─────────
    def _title(self, row, col_start, col_end, text):
        self.ws.merge_cells(start_row=row, start_column=col_start,
                            end_row=row, end_column=col_end)
        c = self.ws.cell(row=row, column=col_start, value=text)
        c.font = FONT_SECTION
        c.fill = FILL_SECTION
        c.alignment = ALIGN_CENTER
        self.ws.row_dimensions[row].height = 24

    def _headers(self, row, items):
        for col, val in items:
            c = self.ws.cell(row=row, column=col, value=val)
            c.font = FONT_HEADER
            c.fill = FILL_HEADER
            c.alignment = ALIGN_CENTER
            c.border = BORDER

    def _set_col_widths(self, widths: dict):
        for col, w in widths.items():
            self.ws.column_dimensions[col].width = w

    # ───────── БЛОК 1: ПРИВЫЧКИ ─────────
    def build_habits(self):
        cfg = self.cfg
        n_habits = len(cfg.habits)
        n_days = cfg.days_in_month
        col_count = 1 + n_days + 2  # имя + дни + итого + %

        self._title(self._row, 1, col_count, "📋 ПРИВЫЧКИ НА МЕСЯЦ")
        self._row += 1

        # Заголовки
        items = [(1, "Привычка")]
        for d in range(1, n_days + 1):
            items.append((d + 1, d))
        items.append((n_days + 2, "Итого"))
        items.append((n_days + 3, "%"))
        self._headers(self._row, items)
        self._row += 1

        habit_start_row = self._row

        # Привычки
        for i, habit in enumerate(cfg.habits):
            r = self._row
            c = self.ws.cell(row=r, column=1, value=habit.name)
            c.font = FONT_BOLD
            c.fill = FILL_LIGHT
            c.alignment = ALIGN_LEFT
            c.border = BORDER

            # Итого (V)
            total_col = n_days + 2
            pct_col = n_days + 3
            cl_start = get_column_letter(2)
            cl_end = get_column_letter(n_days + 1)
            c = self.ws.cell(row=r, column=total_col,
                             value=f'=COUNTIF({cl_start}{r}:{cl_end}{r},"V")')
            c.border = BORDER
            c.alignment = ALIGN_CENTER
            c.font = FONT_BOLD

            # %
            cl_total = get_column_letter(total_col)
            c = self.ws.cell(row=r, column=pct_col,
                             value=f'=IF({cl_total}{r}=0,"",{cl_total}{r}/{n_days})')
            c.number_format = '0%'
            c.border = BORDER
            c.alignment = ALIGN_CENTER

            self._row += 1

        # Условное форматирование для сетки привычек
        grid_range = f"{get_column_letter(2)}{habit_start_row}:{get_column_letter(n_days + 1)}{habit_start_row + n_habits - 1}"
        add_conditional_formatting(self.ws, grid_range)

        # ИТОГО В ДЕНЬ
        self.ws.cell(row=self._row, column=1, value="ИТОГО В ДЕНЬ").font = FONT_BOLD
        for col in range(2, n_days + 2):
            cl = get_column_letter(col)
            c = self.ws.cell(row=self._row, column=col,
                             value=f'=COUNTIF({cl}{habit_start_row}:{cl}{habit_start_row + n_habits - 1},"V")')
            c.border = BORDER
            c.font = Font(bold=True, color=COLORS["primary"])
            c.alignment = ALIGN_CENTER
        add_color_scale(self.ws, f"B{self._row}:{get_column_letter(n_days + 1)}{self._row}")
        self._row += 1

        # Ширины колонок
        widths = {'A': 24}
        for d in range(2, n_days + 2):
            widths[get_column_letter(d)] = 3.5
        widths[get_column_letter(n_days + 2)] = 7
        widths[get_column_letter(n_days + 3)] = 6
        self._set_col_widths(widths)

        # Data validation: только V, X или пусто
        dv = DataValidation(type="list", formula1='"V,X, "', allow_blank=True)
        dv.error = "Только V, X или пусто"
        self.ws.add_data_validation(dv)
        dv.add(grid_range)

        self._row += 2  # отступ

    # ───────── БЛОК 2: БУХГАЛТЕРИЯ ─────────
    def build_finance(self, rows: int = 50):
        cfg = self.cfg
        self._title(self._row, 1, 5, "💰 БУХГАЛТЕРИЯ")
        self._row += 1
        self._headers(self._row, [
            (1, "Дата"), (2, "Категория"), (3, "Описание"),
            (4, f"Доход ({cfg.currency})"), (5, f"Расход ({cfg.currency})")
        ])
        self._row += 1

        first = self._row
        for r in range(first, first + rows):
            for col in range(1, 6):
                self.ws.cell(row=r, column=col).border = BORDER
            # Дата — формат
            self.ws.cell(row=r, column=1).number_format = 'DD.MM.YYYY'
        last = first + rows - 1

        # Validation для категорий
        cat_str = ",".join(c.name for c in cfg.categories)
        dv = DataValidation(type="list", formula1=f'"{cat_str}"', allow_blank=True)
        self.ws.add_data_validation(dv)
        dv.add(f"B{first}:B{last}")

        # Validation для даты
        dv_date = DataValidation(type="date", allow_blank=True)
        dv_date.add(f"A{first}:A{last}")
        self.ws.add_data_validation(dv_date)

        self._set_col_widths({'B': 15, 'C': 25, 'D': 14, 'E': 14})

        # Запоминаем диапазон для сводки
        self.finance_range = (first, last)
        self._row = last + 1

    # ───────── БЛОК 3: СВОДКА ─────────
    def build_summary(self):
        cfg = self.cfg
        first, last = self.finance_range

        self._title(self._row, 1, 5, "📊 СВОДКА ПО ФИНАНСАМ")
        self._row += 1
        cur = cfg.currency
        summary = [
            ("Всего доходов:", f'=SUM(D{first}:D{last})', f'#,##0 {cur}'),
            ("Всего расходов:", f'=SUM(E{first}:E{last})', f'#,##0 {cur}'),
            ("БАЛАНС:", f'=B{self._row}-B{self._row + 1}', f'#,##0 {cur}'),
            ("Потрачено сегодня:",
             f'=SUMIF(A{first}:A{last},TODAY(),E{first}:E{last})', f'#,##0 {cur}'),
        ]
        for label, formula, fmt in summary:
            self.ws.cell(row=self._row, column=1, value=label).font = FONT_BOLD
            c = self.ws.cell(row=self._row, column=2, value=formula)
            c.number_format = fmt
            c.font = FONT_DASHBOARD
            if "БАЛАНС" in label:
                self.ws.cell(row=self._row, column=1).font = Font(bold=True, size=12)
                c.font = Font(bold=True, size=14, color=COLORS["success"])
                c.fill = FILL_GOLD
            self._row += 1
        # Сохраняем абсолютный номер строки с общей суммой расходов (строка "Всего расходов")
        self.expense_total_row = self._row - 3
        # Сохраняем абсолютный номер строки с балансом (строка "БАЛАНС")
        self.balance_row = self._row - 2
        self._row += 1

    # ───────── БЛОК 4: РАСХОДЫ ПО КАТЕГОРИЯМ + PIE ─────────
    def build_categories(self):
        cfg = self.cfg
        first, last = self.finance_range
        cur = cfg.currency

        self._title(self._row, 1, 5, "📈 РАСХОДЫ ПО КАТЕГОРИЯМ")
        self._row += 1
        self._headers(self._row, [
            (1, "Категория"), (2, f"Сумма ({cur})"),
            (3, "% от расходов"), (4, f"Лимит ({cur})"), (5, f"Остаток ({cur})")
        ])
        self._row += 1

        cat_start = self._row
        expense_total_cell = f"B{self.expense_total_row}"  # строка "Всего расходов"

        for i, cat in enumerate(cfg.categories):
            r = self._row
            self.ws.cell(row=r, column=1, value=cat.name).font = FONT_BOLD
            self.ws.cell(row=r, column=2, value=f'=SUMIF(B{first}:B{last},A{r},E{first}:E{last})')
            self.ws.cell(row=r, column=2).number_format = f'#,##0 {cur}'
            self.ws.cell(row=r, column=3, value=f'=IF({expense_total_cell}=0,"",B{r}/{expense_total_cell})')
            self.ws.cell(row=r, column=3).number_format = '0%'
            self.ws.cell(row=r, column=4, value=cat.limit).number_format = f'#,##0 {cur}'
            self.ws.cell(row=r, column=5, value=f'=D{r}-B{r}').number_format = f'#,##0 {cur}'

            for col in range(1, 6):
                self.ws.cell(row=r, column=col).border = BORDER

            # Условное форматирование: остаток
            add_data_bars(self.ws, f"C{r}:C{r}")
            self._row += 1

        cat_end = self._row - 1

        # Pie chart
        pie = PieChart()
        pie.title = "Расходы по категориям"
        pie.style = 10
        data_ref = Reference(self.ws, min_col=2, min_row=cat_start - 1, max_row=cat_end)
        cats_ref = Reference(self.ws, min_col=1, min_row=cat_start, max_row=cat_end)
        pie.add_data(data_ref, titles_from_data=True)
        pie.set_categories(cats_ref)
        pie.width = 16
        pie.height = 12
        self.ws.add_chart(pie, "G{}".format(cat_start - 2))
        self._row += 2

    # ───────── БЛОК 5: ЦЕЛИ + БОНУСЫ ─────────
    def build_goals(self):
        cfg = self.cfg
        cur = cfg.currency
        self._title(self._row, 1, 5, "🎯 ЦЕЛИ МЕСЯЦА + БОНУСЫ ЗА ПРИВЫЧКИ")
        self._row += 1
        self._headers(self._row, [
            (1, "Цель"), (2, f"База ({cur})"),
            (3, f"Бонус за привычки ({cur})"),
            (4, f"Итого ({cur})"), (5, "Прогресс")
        ])
        self._row += 1

        for goal in cfg.goals:
            r = self._row
            habit_row = goal.habit_index + 3  # +3: title(1) + headers(2) + 0-based offset
            self.ws.cell(row=r, column=1, value=goal.name).font = FONT_BOLD
            self.ws.cell(row=r, column=2, value=goal.base).number_format = f'#,##0 {cur}'
            self.ws.cell(row=r, column=3, value=f'=AG{habit_row}*{cfg.habits[goal.habit_index].multiplier}')
            self.ws.cell(row=r, column=3).number_format = f'#,##0 {cur}'
            self.ws.cell(row=r, column=4, value=f'=B{r}+C{r}').number_format = f'#,##0 {cur}'
            self.ws.cell(row=r, column=4).font = Font(bold=True, color=COLORS["success"])
            self.ws.cell(row=r, column=5,
                         value=f'=IF(B{r}=0,"",D{r}/B{r})').number_format = '0%'

            for col in range(1, 6):
                self.ws.cell(row=r, column=col).border = BORDER
            add_data_bars(self.ws, f"E{r}:E{r}", color="63BE7B")
            self._row += 1
        self._row += 1

    # ───────── БЛОК 6: ЕЖЕНЕДЕЛЬНЫЙ ОБЗОР ─────────
    def build_weekly(self):
        self._title(self._row, 1, 9, "📅 ЕЖЕНЕДЕЛЬНЫЙ ОБЗОР")
        self._row += 1
        self._headers(self._row, [
            (1, "Неделя"), (2, "Пн"), (3, "Вт"), (4, "Ср"),
            (5, "Чт"), (6, "Пт"), (7, "Сб"), (8, "Вс"), (9, "Итого")
        ])
        self._row += 1

        first = self._row
        for i in range(1, 5):
            r = self._row
            self.ws.cell(row=r, column=1, value=f"Неделя {i}").font = FONT_BOLD
            for col in range(2, 9):
                self.ws.cell(row=r, column=col).border = BORDER
            c = self.ws.cell(row=r, column=9, value=f'=COUNTIF(B{r}:H{r},"V")')
            c.font = Font(bold=True, color=COLORS["primary"])
            c.alignment = ALIGN_CENTER
            add_conditional_formatting(self.ws, f"B{r}:H{r}")
            self._row += 1

        # Data validation
        dv = DataValidation(type="list", formula1='"V,X, "', allow_blank=True)
        self.ws.add_data_validation(dv)
        dv.add(f"B{first}:H{self._row - 1}")

        # Заметки
        notes = [
            ("✅ Что получилось:", "Давай конкретику — что сработало?"),
            ("❌ Что не получилось:", "Без оценок, только факты"),
            ("📝 План на след. неделю:", "3 главных действия"),
        ]
        for label, placeholder in notes:
            self.ws.cell(row=self._row, column=1, value=label).font = Font(bold=True, italic=True)
            self.ws.merge_cells(start_row=self._row, start_column=2,
                                end_row=self._row + 1, end_column=9)
            self.ws.row_dimensions[self._row].height = 20
            self.ws.row_dimensions[self._row + 1].height = 20
            self._row += 3
        self._row += 1

    # ───────── БЛОК 7-8: ТРЕКЕР НАСТРОЕНИЯ + СТАТИСТИКА ─────────
    def build_mood(self):
        cfg = self.cfg
        self._title(self._row, 1, 3, "😊 ТРЕКЕР НАСТРОЕНИЯ")
        self._title(self._row, 5, 6, "📊 СТАТИСТИКА")
        self._row += 1
        self._headers(self._row, [(1, "Дата"), (2, "Настроение (1-10)"), (3, "Комментарий")])
        self._headers(self._row, [(5, "Метрика"), (6, "Значение")])
        self._row += 1

        mood_start = self._row
        for d in cfg.month_dates:
            r = self._row
            c = self.ws.cell(row=r, column=1, value=d)
            c.number_format = 'DD.MM'
            for col in range(1, 4):
                self.ws.cell(row=r, column=col).border = BORDER
            self._row += 1
        mood_end = self._row - 1

        # Validation для оценки
        dv = DataValidation(type="whole", operator="between",
                            formula1=1, formula2=10, allow_blank=True)
        dv.error = "Только целые числа от 1 до 10"
        self.ws.add_data_validation(dv)
        dv.add(f"B{mood_start}:B{mood_end}")

        # Сохраняем ячейку среднего настроения для дашборда
        self.mood_avg_cell = f"F{mood_start}"

        # Статистика
        stats = [
            (mood_start, "Среднее:", f'=IFERROR(AVERAGE(B{mood_start}:B{mood_end}),"")'),
            (mood_start + 1, "Дней ≥7:", f'=COUNTIF(B{mood_start}:B{mood_end},">=7")'),
            (mood_start + 2, "Минимум:", f'=IFERROR(MIN(B{mood_start}:B{mood_end}),"")'),
            (mood_start + 3, "Максимум:", f'=IFERROR(MAX(B{mood_start}:B{mood_end}),"")'),
            (mood_start + 4, "Дней записано:", f'=COUNT(B{mood_start}:B{mood_end})'),
        ]
        for r, label, formula in stats:
            self.ws.cell(row=r, column=5, value=label).font = FONT_BOLD
            c = self.ws.cell(row=r, column=6, value=formula)
            c.font = FONT_DASHBOARD

        # Цветовая шкала для настроения
        add_color_scale(self.ws, f"B{mood_start}:B{mood_end}")

        self._set_col_widths({'E': 18, 'F': 14, 'C': 25})

        # Линейный график
        chart = LineChart()
        chart.title = "Настроение за месяц"
        chart.y_axis.title = "Балл"
        chart.style = 10
        data_ref = Reference(self.ws, min_col=2, min_row=mood_start - 1, max_row=mood_end)
        cats_ref = Reference(self.ws, min_col=1, min_row=mood_start, max_row=mood_end)
        chart.add_data(data_ref, titles_from_data=True)
        chart.set_categories(cats_ref)
        chart.height = 12
        chart.width = 22
        self.ws.add_chart(chart, "H{}".format(mood_start - 2))
        self._row += 2

    # ───────── БЛОК 9: DASHBOARD ─────────
    def build_dashboard(self):
        cfg = self.cfg
        n_habits = len(cfg.habits)
        n_days = cfg.days_in_month
        cur = cfg.currency

        self._title(self._row, 1, 5, "🏆 ГЛАВНАЯ ПАНЕЛЬ")
        self._row += 1

        dashboard = [
            ("💰 Баланс месяца", f'=D{self.finance_range[0] - 1} - D{self.finance_range[0]}', f'#,##0 {cur}'),
            ("😊 Среднее настроение", f'={self.mood_avg_cell}', '0.0'),
            ("✅ Привычек выполнено (всего)",
             f'=SUM(AG3:AG{2 + n_habits})', '0'),
            ("📈 Лучший день",
             f'=MAX(B{2 + n_habits + 1}:{get_column_letter(n_days + 1)}{2 + n_habits + 1})', '0'),
            ("🎯 Общая сумма к целям",
             f'=SUM(D{self.finance_range[0] + 5}:D{self.finance_range[0] + 7})',
             f'#,##0 {cur}'),
        ]
        for label, formula, fmt in dashboard:
            self.ws.cell(row=self._row, column=1, value=label).font = Font(bold=True, size=12)
            c = self.ws.cell(row=self._row, column=2, value=formula)
            c.font = FONT_DASHBOARD
            c.number_format = fmt
            self._row += 1
        self._row += 1

    # ───────── БЛОК 10: ПРОГРЕСС-БАРЫ (анимированные через формулы) ─────────
    def build_progress_bars(self):
        cfg = self.cfg
        self._title(self._row, 1, 5, "📊 ПРОГРЕСС-БАР ПРИВЫЧЕК (анимированный)")
        self._row += 1
        self._headers(self._row, [
            (1, "Привычка"), (2, "% выполнения"),
            (3, "Визуализация"), (4, "Бонус ₽"), (5, "Статус")
        ])
        self._row += 1

        for i, habit in enumerate(cfg.habits):
            r = self._row
            pct_row = i + 3  # строка с % в блоке привычек
            self.ws.cell(row=r, column=1, value=habit.name).font = FONT_BOLD
            c = self.ws.cell(row=r, column=2, value=f'=AH{pct_row}')
            c.number_format = '0%'

            # Анимированный прогресс-бар (через формулу, Excel сам перерисует)
            self.ws.cell(row=r, column=3,
                         value=f'=REPT("█",ROUND(AH{pct_row}*20,0))&REPT("░",20-ROUND(AH{pct_row}*20,0))'
                         ).font = FONT_MONO

            # Бонус в рублях
            self.ws.cell(row=r, column=4, value=f'=ROUND(AG{pct_row}*{habit.multiplier},0)')
            self.ws.cell(row=r, column=4).number_format = f'#,##0 {cfg.currency}'

            # Статус (эмодзи + текст)
            self.ws.cell(row=r, column=5,
                         value=f'=IF(AH{pct_row}>=0.8,"🔥 Огонь!",'
                               f'IF(AH{pct_row}>=0.5,"💪 Хорошо",'
                               f'IF(AH{pct_row}>=0.2,"🌱 Начало","⏳ Поле начать")))')

            add_data_bars(self.ws, f"B{r}:B{r}", color="63BE7B")
            for col in range(1, 6):
                self.ws.cell(row=r, column=col).border = BORDER
            self._row += 1
        self._set_col_widths({'C': 25})
        self._row += 1

    # ───────── ЗАЩИТА ЛИСТА ─────────
    def protect(self, password: str = ""):
        from openpyxl.worksheet.protection import SheetProtection
        self.ws.protection.sheet = True
        if password:
            self.ws.protection.password = password
        # Разблокировать ячейки ввода (привычки, бухгалтерия, настроение)
        # По умолчанию все заблокированы — открываем input-зоны:
        # Привычки: B3:AF9 (сетка дней)
        n_habits = len(self.cfg.habits)
        n_days = self.cfg.days_in_month
        grid = f"B3:{get_column_letter(n_days + 1)}{2 + n_habits}"
        self._unlock_range(grid)
        # Финансы
        if hasattr(self, 'finance_range'):
            f, l = self.finance_range
            self._unlock_range(f"A{f}:E{l}")
        # Настроение
        self._unlock_range("A69:C99")
        # Заметки
        self._unlock_range("B57:I65")
        # Цели (лимит можно менять)
        self._unlock_range("D35:D40")

    def _unlock_range(self, rng):
        from openpyxl.utils.cell import range_boundaries
        from openpyxl.styles import Protection
        min_col, min_row, max_col, max_row = range_boundaries(rng)
        for row in self.ws.iter_rows(min_row=min_row, max_row=max_row,
                                     min_col=min_col, max_col=max_col):
            for cell in row:
                cell.protection = Protection(locked=False)

    # ───────── ГЛАВНЫЙ МЕТОД ─────────
    def build(self, protected: bool = False) -> Workbook:
        builders = {
            "habits": self.build_habits,
            "finance": lambda: self.build_finance(),
            "summary": self.build_summary,
            "categories": self.build_categories,
            "goals": self.build_goals,
            "weekly": self.build_weekly,
            "mood": self.build_mood,
            "dashboard": self.build_dashboard,
            "progress_bars": self.build_progress_bars,
        }
        for name in BLOCKS:
            builders[name]()
            self._row += 1  # отступ между блоками

        # Финальные настройки
        self.ws.freeze_panes = 'B3'
        self.ws.sheet_view.zoomScale = 90

        if protected:
            self.protect()

        return self.wb

    def save(self, protected: bool = False):
        self.build(protected=protected)
        self.wb.save(self.cfg.filename)
        return self.cfg.filename
