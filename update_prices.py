#!/usr/bin/env python3
"""
استخراج قیمت ارزها، طلا و سکه از arzdigital.com
خروجی: prices.json
"""

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

# ---------- تنظیمات ----------
BASE_DIR = Path(__file__).parent
OUTPUT_FILE = BASE_DIR / "prices.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "fa-IR,fa;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

# آدرس صفحات
URLS = {
    "currencies": "https://arzdigital.com/currencies/",
    "gold": "https://arzdigital.com/gold/",
    "coins": "https://arzdigital.com/gold-coins/",
}

# حداقل تعداد ردیف مورد انتظار (برای جلوگیری از ذخیره داده خالی)
MIN_ROWS = 5


# ---------- توابع کمکی ----------

def fa_to_en_digits(text: str) -> str:
    """تبدیل اعداد فارسی/عربی به انگلیسی"""
    translation = str.maketrans(
        "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
        "01234567890123456789",
    )
    return text.translate(translation)


def clean_number(text: str) -> str:
    """حذف کاما، فاصله و کاراکترهای اضافی از عدد"""
    text = fa_to_en_digits(text)
    text = text.replace(",", "").replace("٬", "").replace(" ", "")
    # حذف کاراکترهای غیرعددی به جز نقطه و منفی
    text = re.sub(r"[^\d.\-]", "", text)
    return text.strip()


def parse_price(text: str) -> float | None:
    """تبدیل متن قیمت به عدد اعشاری"""
    cleaned = clean_number(text)
    if not cleaned or cleaned == "-":
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def parse_change(text: str) -> float | None:
    """استخراج درصد تغییر از متن (مثلاً '1.37%' یا '۱.۳۷٪')"""
    text = fa_to_en_digits(text)
    match = re.search(r"([\d.]+)\s*[%٪]", text)
    if match:
        try:
            return float(match.group(1))
        except ValueError:
            return None
    return None


# ---------- استخراج جدول ----------

def fetch_table(session: requests.Session, url: str, label: str) -> list[dict]:
    """دریافت و استخراج یک جدول از صفحه"""
    print(f"📥 دریافت {label} از {url} ...", file=sys.stderr)

    try:
        resp = session.get(url, headers=HEADERS, timeout=30)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"   ❌ خطا در دریافت: {e}", file=sys.stderr)
        return []

    soup = BeautifulSoup(resp.text, "html.parser")

    # پیدا کردن جدول اصلی
    table = soup.select_one("table.arz-asset-table")
    if not table:
        # تلاش برای پیدا کردن هر جدولی
        table = soup.find("table")
    if not table:
        print(f"   ❌ جدولی پیدا نشد در {url}", file=sys.stderr)
        return []

    rows = []
    tbody = table.find("tbody") or table

    for tr in tbody.find_all("tr"):
        cells = tr.find_all("td")
        if len(cells) < 4:
            continue

        # ستون‌ها: رتبه | نام | قیمت | تغییر | کمترین/بیشترین | نمودار | بروزرسانی
        # نام ارز (ستون دوم)
        name_tag = cells[1].select_one(".arz-asset-table__asset b")
        if not name_tag:
            name_tag = cells[1].find("b")
        name = name_tag.get_text(strip=True) if name_tag else cells[1].get_text(strip=True)

        if not name:
            continue

        # قیمت (ستون سوم)
        price_text = cells[2].get_text(" ", strip=True)
        price = parse_price(price_text)

        # تغییر ۲۴ ساعته (ستون چهارم)
        change_text = cells[3].get_text(" ", strip=True)
        change = parse_change(change_text)

        # کمترین/بیشترین (ستون پنجم) - اگر موجود باشد
        range_text = cells[4].get_text(" ", strip=True) if len(cells) > 4 else ""

        rows.append({
            "name": name,
            "price": price,
            "change_24h": change,
            "range_24h": range_text,
        })

    print(f"   ✅ {len(rows)} ردیف استخراج شد", file=sys.stderr)
    return rows


# ---------- ذخیره ----------

def save_output(data: dict) -> None:
    """ذخیره خروجی در prices.json"""
    data["updated_at"] = datetime.now(timezone.utc).isoformat()
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"💾 ذخیره شد در {OUTPUT_FILE}", file=sys.stderr)


# ---------- main ----------

def main() -> int:
    session = requests.Session()
    result = {}

    for key, url in URLS.items():
        rows = fetch_table(session, url, key)
        if len(rows) < MIN_ROWS:
            print(
                f"⚠️ هشدار: فقط {len(rows)} ردیف برای {key} استخراج شد "
                f"(حداقل انتظار: {MIN_ROWS}) — احتمالاً ساختار صفحه تغییر کرده",
                file=sys.stderr,
            )
        result[key] = rows

    total = sum(len(v) for v in result.values())
    print(f"\n📊 مجموعاً {total} ردیف استخراج شد", file=sys.stderr)

    if total == 0:
        print("❌ هیچ داده‌ای استخراج نشد — خروجی ذخیره نمی‌شود", file=sys.stderr)
        return 1

    save_output(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
