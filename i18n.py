"""Languages for the site.

English is the source. Each other language has a JSON file in i18n/ that maps
the exact English text to its translation. Anything not yet translated falls
back to English, and the build lists what is missing, so adding a language is:
copy translations/zh.json to translations/<code>.json, translate the values, add it to LANGS.

Proper names (clubs, courses, brokers, the site name) are never translated.
Prices are kept in each club's own currency in the record; visitors can view them in
another currency, converted at the week's exchange rate (see pipeline/fx.py).
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from markupsafe import Markup, escape

ROOT = Path(__file__).resolve().parent
DIR = ROOT / "translations"

LANGS = {
    "en": {"name": "English", "html": "en-SG", "hreflang": "en", "prefix": "", "og": "en_SG", "intl": "en-SG", "currency": "LOCAL"},
    "ms": {"name": "Bahasa Melayu", "html": "ms", "hreflang": "ms", "prefix": "/ms", "og": "ms_MY", "intl": "ms-MY", "currency": "MYR"},
    "id": {"name": "Bahasa Indonesia", "html": "id", "hreflang": "id", "prefix": "/id", "og": "id_ID", "intl": "id-ID", "currency": "IDR"},
    "th": {"name": "ไทย", "html": "th", "hreflang": "th", "prefix": "/th", "og": "th_TH", "intl": "th-TH-u-ca-gregory", "currency": "THB"},
    "fil": {"name": "Filipino", "html": "fil", "hreflang": "fil", "prefix": "/fil", "og": "fil_PH", "intl": "fil-PH", "currency": "PHP"},
    "vi": {"name": "Tiếng Việt", "html": "vi", "hreflang": "vi", "prefix": "/vi", "og": "vi_VN", "intl": "vi-VN", "currency": "VND"},
    "zh": {"name": "中文", "html": "zh-Hans", "hreflang": "zh-Hans", "prefix": "/zh", "og": "zh_CN", "intl": "zh-CN", "currency": "CNY"},
    "ja": {"name": "日本語", "html": "ja", "hreflang": "ja", "prefix": "/ja", "og": "ja_JP", "intl": "ja-JP", "currency": "JPY"},
    "ko": {"name": "한국어", "html": "ko", "hreflang": "ko", "prefix": "/ko", "og": "ko_KR", "intl": "ko-KR", "currency": "KRW"},
}
MONTHS_EN = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
MONTHS = {
    "ms": "Jan Feb Mac Apr Mei Jun Jul Ogo Sep Okt Nov Dis".split(),
    "id": "Jan Feb Mar Apr Mei Jun Jul Agu Sep Okt Nov Des".split(),
    "fil": "Ene Peb Mar Abr May Hun Hul Ago Set Okt Nob Dis".split(),
    "th": "ม.ค. ก.พ. มี.ค. เม.ย. พ.ค. มิ.ย. ก.ค. ส.ค. ก.ย. ต.ค. พ.ย. ธ.ค.".split(),
}


class I18n:
    def __init__(self):
        self.code = "en"
        self.table: dict[str, str] = {}
        self.seen: dict[str, set] = {c: set() for c in LANGS}

    def use(self, code: str) -> None:
        self.code = code
        f = DIR / f"{code}.json"
        self.table = json.loads(f.read_text()) if code != "en" and f.exists() else {}

    @property
    def info(self) -> dict:
        return LANGS[self.code]

    def t(self, s: str, **kw) -> str:
        self.seen[self.code].add(s)
        out = self.table.get(s) or s
        return out.format(**kw) if kw else out

    def tm(self, s: str, **kw) -> Markup:
        """Like t, for text with HTML pieces (links) passed in as Markup."""
        self.seen[self.code].add(s)
        return Markup(escape(self.table.get(s) or s)).format(**kw)

    def n(self, one: str, many: str, count: int, **kw) -> str:
        return self.t(one if count == 1 else many, count=count, **kw)

    def date(self, s) -> str:
        d = date.fromisoformat(s) if isinstance(s, str) else s
        if self.code in ("zh", "ja"):
            return f"{d.year}年{d.month}月{d.day}日"
        if self.code == "ko":
            return f"{d.year}년 {d.month}월 {d.day}일"
        if self.code == "vi":
            return f"{d.day}/{d.month}/{d.year}"
        return f"{d.day} {MONTHS.get(self.code, MONTHS_EN)[d.month - 1]} {d.year}"

    def month(self, s) -> str:
        d = date.fromisoformat(s) if isinstance(s, str) else s
        if self.code in ("zh", "ja"):
            return f"{d.year}年{d.month}月"
        if self.code == "ko":
            return f"{d.year}년 {d.month}월"
        if self.code == "vi":
            return f"tháng {d.month}/{d.year}"
        return f"{MONTHS.get(self.code, MONTHS_EN)[d.month - 1]} {d.year}"

    def missing(self) -> dict[str, list[str]]:
        out = {}
        for code in LANGS:
            if code == "en":
                continue
            f = DIR / f"{code}.json"
            table = json.loads(f.read_text()) if f.exists() else {}
            out[code] = sorted(k for k in self.seen[code] if not table.get(k))
        return out


I = I18n()
