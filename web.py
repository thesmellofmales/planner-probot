"""Веб-GUI на Streamlit. Запуск: streamlit run web.py"""
import streamlit as st
import json
import io
from datetime import date

from config import PlannerConfig, Habit, Goal, Category
from core import PlannerBuilder


st.set_page_config(
    page_title="📋 Генератор планера",
    page_icon="📋",
    layout="wide",
)


def config_to_dict(cfg: PlannerConfig):
    return cfg.to_dict()


def dict_to_config(d: dict) -> PlannerConfig:
    return PlannerConfig(
        year=d.get("year", date.today().year),
        month=d.get("month", date.today().month),
        title=d.get("title", "Планер"),
        currency=d.get("currency", "₽"),
        habits=[Habit(**h) for h in d.get("habits", [])],
        goals=[Goal(**g) for g in d.get("goals", [])],
        categories=[Category(**c) for c in d.get("categories", [])],
    )


# === САЙДБАР: ОСНОВНЫЕ НАСТРОЙКИ ===
with st.sidebar:
    st.header("⚙️ Параметры")
    col1, col2 = st.columns(2)
    year = col1.number_input("Год", 2024, 2099, date.today().year)
    month = col2.number_input("Месяц", 1, 12, date.today().month)
    title = st.text_input("Название листа", "Планер")
    currency = st.text_input("Валюта", "₽")
    protected = st.checkbox("🔒 Защитить лист")
    password = st.text_input("Пароль (опц.)", type="password")

# === ОСНОВНАЯ ЧАСТЬ ===
st.title("📋 Генератор Excel-планера")

tab1, tab2, tab3, tab4 = st.tabs(["🎯 Привычки", "💸 Цели", "📂 Категории", "📤 Экспорт"])

with tab1:
    st.subheader("Привычки на месяц")
    if 'habits' not in st.session_state:
        st.session_state.habits = [
            {"name": "Зарядка", "multiplier": 100},
            {"name": "Чтение 30 мин", "multiplier": 150},
        ]
    habits_df = st.data_editor(
        st.session_state.habits,
        num_rows="dynamic",
        column_config={
            "name": st.column_config.TextColumn("Привычка", required=True),
            "multiplier": st.column_config.NumberColumn("₽ за день", min_value=0, step=50),
        },
        key="habits_editor"
    )
    st.session_state.habits = habits_df

with tab2:
    st.subheader("Финансовые цели")
    if 'goals' not in st.session_state:
        st.session_state.goals = [
            {"name": "Накопить на ноутбук", "base": 50000, "habit_index": 0},
        ]
    goals_df = st.data_editor(
        st.session_state.goals,
        num_rows="dynamic",
        column_config={
            "name": st.column_config.TextColumn("Цель", required=True),
            "base": st.column_config.NumberColumn("Сумма ₽", min_value=0, step=1000),
            "habit_index": st.column_config.NumberColumn(
                "Привычка (индекс)", min_value=0, max_value=20
            ),
        },
        key="goals_editor"
    )
    st.session_state.goals = goals_df

with tab3:
    st.subheader("Категории расходов")
    if 'categories' not in st.session_state:
        st.session_state.categories = [
            {"name": "Еда", "limit": 20000},
            {"name": "Транспорт", "limit": 5000},
        ]
    cats_df = st.data_editor(
        st.session_state.categories,
        num_rows="dynamic",
        column_config={
            "name": st.column_config.TextColumn("Категория", required=True),
            "limit": st.column_config.NumberColumn("Лимит ₽", min_value=0, step=500),
        },
        key="cats_editor"
    )
    st.session_state.categories = cats_df

with tab4:
    st.subheader("📥 Скачать планер")

    if st.button("🚀 Сгенерировать Excel", type="primary", use_container_width=True):
        cfg = PlannerConfig(
            year=year, month=month, title=title, currency=currency,
            habits=[Habit(**h) for h in st.session_state.habits],
            goals=[Goal(**g) for g in st.session_state.goals],
            categories=[Category(**c) for c in st.session_state.categories],
        )

        builder = PlannerBuilder(cfg)
        builder.build(protected=protected)

        # В буфер
        buf = io.BytesIO()
        builder.wb.save(buf)
        buf.seek(0)

        st.success(f"✅ Готово! Файл: {cfg.filename}")
        st.download_button(
            label="📥 Скачать .xlsx",
            data=buf.getvalue(),
            file_name=cfg.filename,
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )

    st.divider()
    st.subheader("📋 Импорт/Экспорт JSON-конфигурации")
    col1, col2 = st.columns(2)
    with col1:
        uploaded = st.file_uploader("Загрузить JSON", type=["json"])
        if uploaded:
            d = json.loads(uploaded.read().decode("utf-8"))
            st.session_state.habits = d.get("habits", [])
            st.session_state.goals = d.get("goals", [])
            st.session_state.categories = d.get("categories", [])
            st.success("✅ Загружено!")
    with col2:
        cfg_dump = {
            "year": year, "month": month, "title": title, "currency": currency,
            "habits": st.session_state.habits,
            "goals": st.session_state.goals,
            "categories": st.session_state.categories,
        }
        st.download_button(
            "💾 Скачать JSON-конфиг",
            data=json.dumps(cfg_dump, ensure_ascii=False, indent=2),
            file_name="planner_config.json",
            mime="application/json",
        )
