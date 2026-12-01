"""Weekly exchange rates for showing prices in other currencies.

Memberships trade in Singapore dollars and the record stays in S$. These rates
only change how prices are displayed. Source: ExchangeRate-API's free open
endpoint (no key; the site credits them in the footer, as their terms ask).
If the fetch fails, last week's rates stay in place.
"""
from __future__ import annotations

import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "data" / "fx.json"
URL = "https://open.er-api.com/v6/latest/SGD"
KEEP = ["SGD", "USD", "CNY", "JPY", "KRW", "MYR", "IDR", "THB", "PHP", "VND", "HKD", "AUD", "GBP", "EUR"]


def update() -> str:
    with urllib.request.urlopen(URL, timeout=30) as r:
        data = json.loads(r.read())
    if data.get("result") != "success" or data.get("base_code") != "SGD":
        raise RuntimeError(f"unexpected reply: {data.get('result')}")
    rates = {c: data["rates"][c] for c in KEEP if c in data["rates"]}
    when = datetime.fromtimestamp(data["time_last_update_unix"], tz=timezone.utc).date().isoformat()
    FILE.write_text(json.dumps({"date": when, "base": "SGD", "source": "https://www.exchangerate-api.com", "rates": rates}, indent=2) + "\n")
    return when


if __name__ == "__main__":
    print("rates as of", update())
