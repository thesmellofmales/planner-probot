# -*- coding: utf-8 -*-
"""AI-помощник для планера. Ollama или OpenAI."""
import os
import logging
from datetime import datetime, date
from pathlib import Path
from openpyxl import load_workbook

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

logger = logging.getLogger(__name__)

# Конфигурация
AI_PROVIDER = os.getenv("AI_PROVIDER", "ollama")
AI_MODEL = os.getenv("AI_MODEL", "llama3.2:3b")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama3-70b-8192")


# ═══════════════════════════════════════════════════════════
# СБОР ДАННЫХ ИЗ EXCEL
# ═══════════════════════════════════════════════════════════
class PlannerContext:
    def __init__(self, excel_path):
        self.excel_path = excel_path
        if not Path(excel_path).exists():
            raise FileNotFoundError(f"❌ Файл не найден: {excel_path}")
        self.wb = load_workbook(excel_path)
        self.ws = self.wb.active

    def get_habits(self):
        habits = []
        for row in range(3, 20):
            name = self.ws.cell(row=row, column=1).value
            if not name or name == "ИТОГО В ДЕНЬ":
                break
            done = sum(
                1 for col in range(2, 33)
                if self.ws.cell(row=row, column=col).value == "V"
            )
            habits.append({"name": name, "done": done, "total": 31})
        return habits

    def get_mood(self):
        moods = []
        for row in range(111, 142):
            score = self.ws.cell(row=row, column=2).value
            if isinstance(score, (int, float)):
                moods.append(int(score))
        return moods

    def get_finance(self):
        income = 0
        expense = 0
        for row in range(15, 100):
            inc = self.ws.cell(row=row, column=4).value
            exp = self.ws.cell(row=row, column=5).value
            if isinstance(inc, (int, float)):
                income += inc
            if isinstance(exp, (int, float)):
                expense += exp
        return income, expense

    def get_summary(self):
        habits = self.get_habits()
        moods = self.get_mood()
        income, expense = self.get_finance()

        if habits:
            habits_text = "\n".join(
                f"  - {h['name']}: {h['done']}/{h['total']} ({h['done']/h['total']*100:.0f}%)"
                for h in habits
            )
        else:
            habits_text = "  (нет данных)"

        avg_mood = sum(moods) / len(moods) if moods else 0
        balance = income - expense

        return f"""📅 Период: {datetime.now().strftime('%B %Y')}

📋 ПРИВЫЧКИ:
{habits_text}

😊 НАСТРОЕНИЕ:
  Среднее: {avg_mood:.1f}/10
  Записей: {len(moods)}

💰 ФИНАНСЫ:
  Доход: {income:,.0f} ₽
  Расход: {expense:,.0f} ₽
  Баланс: {balance:,.0f} ₽"""


# ═══════════════════════════════════════════════════════════
# AI-КЛИЕНТ
# ═══════════════════════════════════════════════════════════
def ask_ai(system_prompt, user_prompt):
    """Универсальный вызов AI (Ollama, OpenAI или Groq)."""
    try:
        if AI_PROVIDER == "groq":
            from openai import OpenAI
            if not GROQ_API_KEY:
                return "❌ GROQ_API_KEY не задан в .env"
            client = OpenAI(
                api_key=GROQ_API_KEY,
                base_url="https://api.groq.com/openai/v1"
            )
            response = client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.7,
                max_tokens=800
            )
            return response.choices[0].message.content

        elif AI_PROVIDER == "openai":
            from openai import OpenAI
            if not OPENAI_API_KEY:
                return "❌ OPENAI_API_KEY не задан в .env"
            client = OpenAI(api_key=OPENAI_API_KEY)
            response = client.chat.completions.create(
                model=AI_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.7,
                max_tokens=800
            )
            return response.choices[0].message.content
        else:
            # Ollama
            import requests
            response = requests.post(
                f"{OLLAMA_URL}/api/chat",
                json={
                    "model": AI_MODEL,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    "stream": False
                },
                timeout=120
            )
            response.raise_for_status()
            return response.json()["message"]["content"]
    except Exception as e:
        logger.error(f"AI error: {e}")
        err_str = str(e)
        if "Connection refused" in err_str or "Max retries" in err_str:
            return ("❌ AI-ассистент недоступен.\n\n"
                    "💡 Настройка:\n"
                    "1. Запусти Ollama: ollama serve\n"
                    "2. Или укажи OPENAI_API_KEY в .env\n"
                    "3. Или укажи GROQ_API_KEY в .env (бесплатно)\n"
                    "4. Потом попробуй снова")
        return f"Ошибка AI: {e}"


# ═══════════════════════════════════════════════════════════
# КОМАНДЫ
# ═══════════════════════════════════════════════════════════
class AIAssistant:
    def __init__(self, excel_path):
        self.excel_path = excel_path

    def _get_context(self):
        try:
            ctx = PlannerContext(self.excel_path)
            return ctx.get_summary()
        except FileNotFoundError as e:
            return str(e)

    def analyze(self):
        data = self._get_context()
        if data.startswith("❌"):
            return data
        system = """Ты — дружелюбный AI-коуч по привычкам и продуктивности. 
Отвечай по-русски, кратко (до 250 слов), используй эмодзи и списки. 
Не повторяй данные, а анализируй их. В конце дай 2-3 конкретных совета."""
        user = f"""Вот данные моего планера за месяц:

{data}

Проанализируй:
1. Что хорошо получается?
2. Где проблемы и зоны роста?
3. 3 конкретных совета на следующую неделю"""
        return ask_ai(system, user)

    def motivate(self):
        data = self._get_context()
        if data.startswith("❌"):
            return data
        system = """Ты — мотивирующий наставник. Отвечай кратко (до 80 слов), 
вдохновляюще, по-русски, без пафоса. Используй 1-2 эмодзи."""
        user = f"""Вот мои данные:
{data}

Дай 1 мощную мотивационную фразу и предложи 1 микро-привычку на 5 минут, 
которую можно сделать прямо сейчас."""
        return ask_ai(system, user)

    def ask_question(self, question):
        data = self._get_context()
        if data.startswith("❌"):
            return data
        system = """Ты — аналитик данных. Отвечай на основе фактов из данных пользователя. 
Не выдумывай. Если данных не хватает — скажи прямо."""
        user = f"""Данные пользователя:
{data}

Вопрос: {question}"""
        return ask_ai(system, user)


# ═══════════════════════════════════════════════════════════
# CLI
# ═══════════════════════════════════════════════════════════
if __name__ == "__main__":
    import sys
    excel = os.getenv("EXCEL_FILE", "Планер_July_2026.xlsx")
    if not Path(excel).exists():
        for f in Path("data").glob("*.xlsx"):
            excel = str(f)
            break

    if len(sys.argv) < 2:
        print("Использование:")
        print("  python ai/assistant.py analyze")
        print("  python ai/assistant.py motivate")
        print("  python ai/assistant.py ask 'мой вопрос'")
        sys.exit(0)

    assistant = AIAssistant(excel)
    cmd = sys.argv[1]
    if cmd == "analyze":
        print("🤖 Анализирую данные (до 30 сек)...\n")
        print(assistant.analyze())
    elif cmd == "motivate":
        print("🔥 Готовлю мотивацию...\n")
        print(assistant.motivate())
    elif cmd == "ask" and len(sys.argv) > 2:
        print("🤖 Думаю...\n")
        print(assistant.ask_question(" ".join(sys.argv[2:])))
    else:
        print("❌ Неизвестная команда")
