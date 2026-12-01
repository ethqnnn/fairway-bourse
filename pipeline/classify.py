"""Maps a raw listing (title + price) to a club and a membership class.

Rules are deliberately simple and readable. Anything that doesn't match a
known club is ignored (e.g. Malaysian clubs listed on the same site). Anything
that matches a club but not a class is kept as "type not stated" and shown on
the club page without counting toward the index.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

CLUB_PATTERNS = [
    ("sicc", r"\bsicc\b|singapore island country"),
    ("sentosa", r"sentosa"),
    ("tmcc", r"tanah\s*merah|\btmcc\b"),
    ("laguna", r"laguna national|laguna golf"),
    ("seletar", r"seletar"),
    ("orchid", r"orchid country|orchid club|orchid cc|\bocc\b"),
    ("warren", r"\bwarren\b"),
    ("changi", r"changi golf|changi cc|changi country"),
    ("keppel", r"\bkeppel\b"),
]
NOT_SINGAPORE = r"horizon hills|hidden castle|johor|batam|bintan|malaysia|kuala lumpur|\bkl\b"


def _has(text, pattern):
    return re.search(pattern, text, re.I) is not None


def club_of(title: str) -> str | None:
    if _has(title, NOT_SINGAPORE):
        return None
    for club_id, pattern in CLUB_PATTERNS:
        if _has(title, pattern):
            return club_id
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
    return None, None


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


def plausible_price(price) -> bool:
    try:
        return 500 <= float(price) <= 5_000_000
    except (TypeError, ValueError):
        return False
