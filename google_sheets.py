"""Интеграция с Google Sheets через gspread + service account.

НАСТРОЙКА:
1. https://console.cloud.google.com → создать проект
2. Включить Google Sheets API и Google Drive API
3. Создать Service Account → скачать JSON-ключ
4. Положить ключ как credentials.json (в .gitignore!)
5. Открыть доступ к таблице для email из Service Account
"""
import os
from pathlib import Path
import gspread
from google.oauth2.service_account import Credentials
from openpyxl import load_workbook

from config import PlannerConfig
from core import PlannerBuilder


SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.file",
]


def get_client(credentials_path: str = "credentials.json"):
    creds = Credentials.from_service_account_file(credentials_path, scopes=SCOPES)
    return gspread.authorize(creds)


def upload_excel(cfg: PlannerConfig, sheet_name: str = None,
                 credentials_path: str = "credentials.json",
                 share_email: str = None) -> str:
    """
    Конвертирует .xlsx в Google Sheets и расшаривает.

    Returns: URL таблицы.
    """
    # 1. Сначала генерируем .xlsx
    builder = PlannerBuilder(cfg)
    builder.build()
    xlsx_path = cfg.filename
    builder.wb.save(xlsx_path)

    # 2. Загружаем через gspread
    gc = get_client(credentials_path)
    sheet_name = sheet_name or Path(xlsx_path).stem

    # Создаём новую таблицу из файла
    sh = gc.open(sheet_name)
    # Удаляем дефолтный пустой лист
    default_ws = sh.sheet1
    default_ws.clear()

    # Копируем данные из xlsx
    wb = load_workbook(xlsx_path)
    ws = wb.active

    rows_data = []
    for row in ws.iter_rows(values_only=True):
        # Конвертируем datetime → string для gspread
        clean = []
        for v in row:
            if hasattr(v, 'isoformat'):
                clean.append(v.isoformat())
            else:
                clean.append(v)
        rows_data.append(clean)

    # Пишем порциями (лимит Google — 10к ячеек за запрос)
    chunk = 1000
    for i in range(0, len(rows_data), chunk):
        default_ws.update(f"A{i+1}", rows_data[i:i+chunk], value_input_option="USER_ENTERED")

    # Формулы сохраняем как формулы (через USER_ENTERED)
    # Графики и условное форматирование нужно пересоздать через API

    if share_email:
        sh.share(share_email, perm_type="user", role="writer")

    url = sh.url
    print(f"✅ Google Sheets: {url}")
    return url


def export_to_excel(sheet_id: str, output: str,
                    credentials_path: str = "credentials.json"):
    """Скачать Google Sheets обратно в .xlsx."""
    gc = get_client(credentials_path)
    sh = gc.open_by_key(sheet_id)
    sh.export(output, file_format="xlsx")
    return output


# === Пример: двусторонняя синхронизация (через polling) ===
def sync_from_sheet(sheet_id: str, cell_range: str,
                    credentials_path: str = "credentials.json"):
    """Получить значения из указанного диапазона."""
    gc = get_client(credentials_path)
    sh = gc.open_by_key(sheet_id)
    return sh.sheet1.get(cell_range)


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python google_sheets.py upload [email]")
        sys.exit(1)
    if sys.argv[1] == "upload":
        cfg = PlannerConfig()
        share = sys.argv[2] if len(sys.argv) > 2 else None
        upload_excel(cfg, share_email=share)
