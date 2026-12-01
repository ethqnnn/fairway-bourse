"""Maps a raw listing (title + price) to a club and a membership class.

Rules are deliberately simple and readable. Club name patterns live in the
register (data/registry.json, "patterns" on each club). A search on one
country's site only matches that country's clubs, except that Singapore
listings may name a Johor club (sellers there often advertise in S$).
Anything that matches a club but not a class is kept as "type not stated"
and shown on the club page without counting toward the index.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

REGISTRY = Path(__file__).resolve().parent.parent / "data" / "registry.json"
NOT_SINGAPORE = r"hidden castle|batam|bintan|malaysia|kuala lumpur|\bkl\b"
JOHOR = r"johor|\bjb\b|horizon hills|palm resort|ponderosa|iskandar|senai"
# A lease or rental is not a sale; a sports or social membership is not golf.
NOT_A_SALE = r"for\s+(lease|rent)|\blease\b|\brent(al)?\b|sewa"
NOT_GOLF = r"non[-\s]?golf|sports? (club )?member|\bsocial\b|\bsport club\b"


@lru_cache(maxsize=1)
def _registry():
    return json.loads(REGISTRY.read_text())


def clubs_in(country: str) -> list[dict]:
    return [c for c in _registry()["clubs"] if c.get("country", "SG") == country and c.get("patterns")]


def club_currency(club_id: str) -> str:
    reg = _registry()
    c = next((c for c in reg["clubs"] if c["id"] == club_id), None)
    return reg["countries"][c.get("country", "SG")]["currency"] if c else "SGD"


def _has(text, pattern):
    return re.search(pattern, text, re.I) is not None


def club_of(title: str, country: str = "SG") -> str | None:
    """The club a listing title names, among the clubs of the country whose site it came from."""
    if country == "SG":
        if _has(title, JOHOR):  # Johor clubs advertised to Singapore buyers
            for c in clubs_in("MY"):
                if _has(title, c["patterns"]):
                    return c["id"]
            return None
        if _has(title, NOT_SINGAPORE):
            return None
    for c in clubs_in(country):
        if _has(title, c["patterns"]):
            return c["id"]
    return None


def class_of(club_id: str, title: str) -> tuple[str | None, str | None]:
    """Returns (class_uid or None, note)."""
    t = title.lower()
    social = _has(t, r"\bsocial\b")
    foreign = _has(t, r"foreign") and not _has(t, r"local\s*(?:&|and|/|,)\s*foreign")
    corporate = _has(t, r"corporate") and not _has(t, r"local.*corporate|ind\s*/\s*corp")
    if club_id == "sicc":
        return ("FB-SG-SICC-ORD-F" if foreign else "FB-SG-SICC-ORD-L"), None
    if club_id == "sentosa":
        if corporate:
            return "FB-SG-SENTOSA-CORP-L", None
        return ("FB-SG-SENTOSA-ORD-F" if foreign else "FB-SG-SENTOSA-ORD-L"), None
    if club_id == "tmcc":
        return (None, "Social membership") if social else ("FB-SG-TMCC-ORD-L", None)
    if club_id == "laguna":
        if _has(t, r"weekday") and not _has(t, r"weekend|all days"):
            return "FB-SG-LAGUNA-WKDY", None
        if _has(t, r"all days|weekend|full"):
            return "FB-SG-LAGUNA-FULL", None
        return None, "Membership type not stated in the advert"
    if club_id == "seletar":
        if social:
            return None, "Social membership"
        return ("FB-SG-SELETAR-ORD-F" if foreign else "FB-SG-SELETAR-ORD-L"), None
    if club_id == "orchid":
        return (None, "Social membership") if social else ("FB-SG-ORCHID-GOLD-L", None)
    if club_id == "warren":
        if social:
            return "FB-SG-WARREN-SOC", None
        if _has(t, r"lad(y|ies)"):
            return None, "Ladies membership"
        return "FB-SG-WARREN-GOLF", None
    if club_id == "changi":
        return (None, "Social membership") if social else ("FB-SG-CHANGI-FULL", None)
    if club_id == "keppel":
        return (None, "Social membership") if social else ("FB-SG-KEPPEL-GOLF", None)
    return _generic_class(club_id, t)


def _generic_class(club_id: str, t: str) -> tuple[str | None, str | None]:
    """Clubs outside Singapore: a class whose "match" words appear wins, else the club's default class.
    Leases and non-golf memberships are kept off the index."""
    c = next((c for c in _registry()["clubs"] if c["id"] == club_id), None)
    if not c:
        return None, None
    if _has(t, NOT_A_SALE):
        return None, "For lease, not a sale"
    if _has(t, NOT_GOLF):
        return None, "Non-golf membership"
    for k in c["classes"]:
        if k.get("match") and _has(t, k["match"]):
            return k["uid"], None
    default = next((k for k in c["classes"] if k.get("default")), None)
    return (default["uid"], None) if default else (None, "Membership type not stated in the advert")


AGE = re.compile(r"(\d+|a|an)\s+(minute|hour|day|week|month|year)s?\s+ago", re.I)


def posted_from_age(age: str | None, seen: date) -> str | None:
    if not age:
        return None
    m = AGE.search(age)
    if not m:
        return None
    n = 1 if m.group(1).lower() in ("a", "an") else int(m.group(1))
    unit = m.group(2).lower()
    days = {"minute": 0, "hour": 0, "day": 1, "week": 7, "month": 30, "year": 365}[unit] * n
    return (seen - timedelta(days=days)).isoformat()


# Rough bounds per currency: a price outside them is a typo, a deposit or a monthly fee.
PRICE_BOUNDS = {"SGD": (500, 5_000_000), "MYR": (1_000, 3_000_000), "PHP": (50_000, 500_000_000),
                "THB": (20_000, 30_000_000), "IDR": (10_000_000, 50_000_000_000), "VND": (10_000_000, 50_000_000_000)}


def plausible_price(price, currency: str = "SGD") -> bool:
    lo, hi = PRICE_BOUNDS.get(currency, PRICE_BOUNDS["SGD"])
    try:
        return lo <= float(price) <= hi
    except (TypeError, ValueError):
        return False
