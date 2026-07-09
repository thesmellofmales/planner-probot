"""Streamlit dashboard for Planner Pro. Run: streamlit run powerbi/dashboard.py"""
import os
import sys
from pathlib import Path
from datetime import datetime, date

sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st
import pandas as pd
from openpyxl import load_workbook

EXCEL_FILE = os.getenv("EXCEL_FILE", "Планер_July_2026.xlsx")


def load_excel_data(filepath: str):
    wb = load_workbook(filepath)
    ws = wb.active
    return ws, wb


def parse_habits(ws):
    habits = []
    for row in range(3, 20):
        name = ws.cell(row=row, column=1).value
        if not name or name == "ИТОГО В ДЕНЬ":
            break
        days = []
        for day in range(1, 32):
            col = day + 1
            val = ws.cell(row=row, column=col).value
            marked = str(val).strip().upper() == "V" if val else False
            days.append(marked)
        habits.append({"name": name, "days": days})
    return habits


def parse_finance(ws):
    records = []
    for row in range(15, 200):
        cell_date = ws.cell(row=row, column=1).value
        category = ws.cell(row=row, column=2).value
        if not cell_date and not category:
            break
        if isinstance(cell_date, datetime):
            row_date = cell_date.date()
        elif isinstance(cell_date, date):
            row_date = cell_date
        else:
            continue
        description = ws.cell(row=row, column=3).value or ""
        income = ws.cell(row=row, column=4).value or 0
        expense = ws.cell(row=row, column=5).value or 0
        records.append({
            "date": row_date, "category": category or "",
            "description": description,
            "income": float(income), "expense": float(expense)
        })
    return records


def parse_mood(ws):
    records = []
    for row in range(111, 142):
        cell_date = ws.cell(row=row, column=1).value
        score = ws.cell(row=row, column=2).value
        if cell_date is None:
            continue
        if isinstance(cell_date, datetime):
            row_date = cell_date.date()
        elif isinstance(cell_date, date):
            row_date = cell_date
        else:
            continue
        comment = ws.cell(row=row, column=3).value or ""
        records.append({
            "date": row_date, "score": int(score) if score else 0,
            "comment": comment
        })
    return records


st.set_page_config(page_title="Planner Pro Dashboard", layout="wide")
st.title("Planner Pro Dashboard")

try:
    ws, wb = load_excel_data(EXCEL_FILE)
except FileNotFoundError:
    st.error(f"Excel file not found: {EXCEL_FILE}")
    st.info("Run: python cli.py --year 2026 --month 7")
    st.stop()

tab1, tab2, tab3, tab4 = st.tabs([
    "Habits Heatmap", "Finance",
    "Mood Tracker", "Export Power BI"
])

with tab1:
    st.subheader("Heatmap")
    habits = parse_habits(ws)
    if habits:
        data = []
        for h in habits:
            for i, marked in enumerate(h["days"]):
                data.append({"Habit": h["name"], "Day": i + 1, "Done": 1 if marked else 0})
        df = pd.DataFrame(data)
        pivot = df.pivot_table(index="Habit", columns="Day", values="Done", aggfunc="sum")
        st.dataframe(pivot, use_container_width=True)
        st.bar_chart(df.groupby("Day")["Done"].sum())
    else:
        st.info("No habits found")

with tab2:
    st.subheader("Finance Overview")
    records = parse_finance(ws)
    if records:
        df = pd.DataFrame(records)
        total_income = df["income"].sum()
        total_expense = df["expense"].sum()
        col1, col2, col3 = st.columns(3)
        col1.metric("Total Income", f"{total_income:.0f} rub")
        col2.metric("Total Expense", f"{total_expense:.0f} rub")
        col3.metric("Balance", f"{total_income - total_expense:.0f} rub")
        st.subheader("Expenses by Category")
        cats = df.groupby("category")["expense"].sum().sort_values(ascending=False)
        st.bar_chart(cats)
        st.dataframe(df.sort_values("date", ascending=False), use_container_width=True)
    else:
        st.info("No finance records found")

with tab3:
    st.subheader("Mood Tracker")
    moods = parse_mood(ws)
    if moods:
        df = pd.DataFrame(moods)
        avg_mood = df["score"].mean()
        col1, col2 = st.columns(2)
        col1.metric("Average Mood", f"{avg_mood:.1f}/10")
        col2.metric("Days Tracked", len(df))
        st.line_chart(df.set_index("date")["score"])
        st.dataframe(df.sort_values("date", ascending=False), use_container_width=True)
    else:
        st.info("No mood records found")

with tab4:
    st.subheader("Export for Power BI")

    from powerbi.exporter import PowerBiExporter
    exporter = PowerBiExporter(EXCEL_FILE)

    col1, col2 = st.columns(2)
    with col1:
        if st.button("Export Habits CSV"):
            csv = exporter.export_habits_csv()
            st.download_button("Download habits.csv", csv,
                               file_name="habits.csv", mime="text/csv")
    with col2:
        if st.button("Export Finance CSV"):
            csv = exporter.export_finance_csv()
            st.download_button("Download finance.csv", csv,
                               file_name="finance.csv", mime="text/csv")

    col3, col4 = st.columns(2)
    with col3:
        if st.button("Export Mood CSV"):
            csv = exporter.export_mood_csv()
            st.download_button("Download mood.csv", csv,
                               file_name="mood.csv", mime="text/csv")
    with col4:
        if st.button("Export Gamification CSV"):
            csv = exporter.export_gamification_csv()
            st.download_button("Download gamification.csv", csv,
                               file_name="gamification.csv", mime="text/csv")

    st.info("Files can be imported to Power BI Desktop via 'Get Data -> Text/CSV'")
    st.info("Or open directly in Excel for analysis")
