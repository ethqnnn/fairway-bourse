"""Weekly exchange rates for showing prices in other currencies.

Each membership is recorded in its own country's currency (S$, RM, P and so on).
These rates change how prices are displayed, and convert the odd listing
advertised in another currency (a Johor club priced in S$, say) into the
club's own currency before it is recorded. Source: ExchangeRate-API's free open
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


def rates() -> dict:
    return json.loads(FILE.read_text())["rates"] if FILE.exists() else {"SGD": 1}


def convert(amount: float, from_cur: str, to_cur: str) -> int | None:
    """Converts using this week's rates (all quoted per S$1). None if a rate is missing."""
    r = rates()
    if from_cur == to_cur:
        return int(round(amount))
    if from_cur not in r or to_cur not in r:
        return None
    return int(round(amount / r[from_cur] * r[to_cur]))


if __name__ == "__main__":
    print("rates as of", update())
