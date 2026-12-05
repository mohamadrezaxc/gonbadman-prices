#!/usr/bin/env python3
"""استخراج قیمت دلار، لیر، طلای ۱۸ عیار و سکه از arzdigital.com"""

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

URLS = {
    "currencies": "https://arzdigital.com/currencies/",
    "gold": "https://arzdigital.com/gold/",
    "coins": "https://arzdigital.com/gold-coins/",
}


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


def fetch_html(session: requests.Session, url: str) -> str | None:
    try:
        resp = session.get(url, headers=HEADERS, timeout=30)
        resp.raise_for_status()
        return resp.text
    except requests.RequestException as e:
        print(f"خطا در دریافت {url}: {e}", file=sys.stderr)
        return None


def find_price(html: str, *keywords: str) -> int | None:
    """جستجوی قیمت در جدول بر اساس کلمات کلیدی نام"""
    if not html:
        return None
    soup = BeautifulSoup(html, "html.parser")
    table = soup.select_one("table.arz-asset-table") or soup.find("table")
    if not table:
        return None
    tbody = table.find("tbody") or table
    for tr in tbody.find_all("tr"):
        cells = tr.find_all("td")
        if len(cells) < 3:
            continue
        name_tag = cells[1].select_one(".arz-asset-table__asset b") or cells[1].find("b")
        name = (name_tag or cells[1]).get_text(strip=True)
        if all(kw in name for kw in keywords):
            price = parse_price(cells[2].get_text(" ", strip=True))
            if price:
                return price
    return None


def main() -> int:
    session = requests.Session()

    currencies_html = fetch_html(session, URLS["currencies"])
    gold_html = fetch_html(session, URLS["gold"])
    coins_html = fetch_html(session, URLS["coins"])

    dollar = find_price(currencies_html, "دلار")
    lira = find_price(currencies_html, "لیر")
    gold18 = find_price(gold_html, "۱۸") or find_price(gold_html, "18")
    coin = find_price(coins_html, "تمام") or find_price(coins_html, "امامی")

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
    return 0 if any([dollar, lira, gold18, coin]) else 1


if __name__ == "__main__":
    sys.exit(main())
