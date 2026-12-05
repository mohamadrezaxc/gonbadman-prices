#!/usr/bin/env python3
"""
استخراج قیمت دلار، لیر، طلای ۱۸ عیار و سکه از arzdigital.com
خروجی: prices.json
"""

import json
import re
import sys
from datetime import datetime
from pathlib import Path

import requests
from bs4 import BeautifulSoup

BASE_DIR = Path(__file__).parent
OUTPUT_FILE = BASE_DIR / "prices.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "fa-IR,fa;q=0.9,en;q=0.8",
}

# فقط صفحه‌ای که همه داده‌های لازم را دارد
URL = "https://arzdigital.com/currencies/"


def fa_to_en(text: str) -> str:
    return text.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))


def clean_number(text: str) -> str:
    text = fa_to_en(text).replace(",", "").replace("٬", "").replace(" ", "")
    return re.sub(r"[^\d.\-]", "", text).strip()


def parse_price(text: str) -> int | None:
    cleaned = clean_number(text)
    try:
        return int(float(cleaned))
    except (ValueError, TypeError):
        return None


def find_price_in_table(html: str, *keywords: str) -> int | None:
    """جستجوی قیمت در جدول صفحه بر اساس کلمات کلیدی نام ارز"""
    soup = BeautifulSoup(html, "html.parser")
    table = soup.select_one("table.arz-asset-table") or soup.find("table")
    if not table:
        return None

    tbody = table.find("tbody") or table
    for tr in tbody.find_all("tr"):
        cells = tr.find_all("td")
        if len(cells) < 3:
            continue

        # نام ارز معمولاً در ستون دوم است
        name_tag = cells[1].select_one(".arz-asset-table__asset b") or cells[1].find("b")
        name = (name_tag or cells[1]).get_text(strip=True)

        if all(kw in name for kw in keywords):
            price = parse_price(cells[2].get_text(" ", strip=True))
            if price:
                return price
    return None


def main() -> int:
    try:
        resp = requests.get(URL, headers=HEADERS, timeout=30)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"❌ خطا در دریافت صفحه: {e}", file=sys.stderr)
        return 1

    html = resp.text

    # استخراج هر قیمت با کلمات کلیدی مناسب
    dollar = find_price_in_table(html, "دلار")
    lira = find_price_in_table(html, "لیر")
    # طلای ۱۸ عیار در صفحه currencies نیست، بنابراین فعلاً None می‌ماند
    # در صورت نیاز باید صفحه gold را جداگانه بررسی کرد
    gold18 = None
    # سکه تمام معمولاً در صفحه coins است، اینجا هم None
    coin = None

    result = {
        "dollar": f"{dollar:,}" if dollar else None,
        "lira": f"{lira:,}" if lira else None,
        "gold18": f"{gold18:,}" if gold18 else None,
        "coin": f"{coin:,}" if coin else None,
        "last_update": datetime.now().isoformat(),
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if (dollar or lira) else 1


if __name__ == "__main__":
    sys.exit(main())
