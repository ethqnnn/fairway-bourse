"""The source check every fetch goes through before a page is read.

A page is read only if:
1. its site is in data/source_register.json with a decision that allows this use
   (see that file for what each decision means), and
2. the site's robots.txt, fetched fresh on this run, allows the page for both
   our own user agent and Firecrawl's, and carries no Content-Signal
   ai-input=no when prices are to be pulled out by a language model.

If robots.txt cannot be read, or answers with a bot check, the site is skipped for
this run: we fail closed, never open. A plain web page in place of robots.txt
(a 'Not Found' page sent with status 200) holds no rules, as RFC 9309 reads it. Every skip is kept in SKIPPED for the weekly report.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

ROOT = Path(__file__).resolve().parents[2]
REGISTER = ROOT / "data" / "source_register.json"
OUR_AGENT = "FairwayBourse"
AGENTS = (OUR_AGENT, "FirecrawlAgent")
UA = f"{OUR_AGENT}/1.0 (+https://www.fairwaybourse.com/method/)"

# which decisions allow which use
ALLOWS = {
    "automatic": {"prices", "watch", "filing"},
    "watch_only": {"watch"},
    "public_filing": {"filing"},
}

SKIPPED: list[str] = []
_robots: dict[str, tuple[RobotFileParser | None, str, str]] = {}  # host -> (parser, why-not, raw text)


class Blocked(RuntimeError):
    """Raised instead of fetching a page the source check does not allow."""


def _sites() -> dict:
    return json.loads(REGISTER.read_text())["sites"]


def host_of(url: str) -> str:
    h = (urlparse(url).hostname or "").lower()
    return h[4:] if h.startswith("www.") else h


def entry_for(host: str) -> tuple[str | None, dict | None]:
    """The register entry for a host, also matching a parent domain (edge.pse.com.ph -> pse.com.ph)."""
    sites = _sites()
    parts = host.split(".")
    for i in range(len(parts) - 1):
        key = ".".join(parts[i:])
        if key in sites:
            return key, sites[key]
    return None, None


def _fetch_robots(scheme_host: str) -> tuple[int, str, str]:
    req = urllib.request.Request(scheme_host + "/robots.txt", headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read(500_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, "", ""


BOT_CHECK = re.compile(r"just a moment|verif(y|ied|ying|ication)|captcha|challenge|checking your browser|cf-chl|attention required|access denied", re.I)


def _looks_like_html(ctype: str, body: str) -> bool:
    return "html" in ctype.lower() or bool(re.search(r"<\s*(!doctype|html|head|body|script)\b", body[:5000], re.I))


def _title(body: str) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", body, re.I | re.S)
    return " ".join((m.group(1) if m else body[:80]).split())[:80]


def _content_signal(body: str) -> dict[str, str]:
    """Content-Signal values in the 'User-agent: *' group (e.g. {'ai-input': 'no'})."""
    signals, in_star = {}, False
    for line in body.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        k, v = (s.strip() for s in line.split(":", 1))
        if k.lower() == "user-agent":
            in_star = v == "*"
        elif k.lower() == "content-signal" and in_star:
            for part in v.split(","):
                if "=" in part:
                    a, b = (s.strip().lower() for s in part.split("=", 1))
                    signals[a] = b
    return signals


def robots_for(url: str, fetch=_fetch_robots) -> tuple[RobotFileParser | None, str, str]:
    p = urlparse(url)
    key = f"{p.scheme}://{p.netloc}".lower()
    if key in _robots:
        return _robots[key]
    try:
        status, ctype, body = fetch(key)
    except Exception as e:  # time-out, DNS, TLS: skip the site this run
        result = (None, f"robots.txt could not be read ({type(e).__name__})", "")
    else:
        rp = RobotFileParser()
        if status in (404, 410):
            rp.parse([])  # no robots.txt: no rules
            result = (rp, "", "")
        elif status in (401, 403):
            result = (None, f"robots.txt refused ({status})", "")
        elif status != 200:
            result = (None, f"robots.txt returned {status}", "")
        elif _looks_like_html(ctype, body) and BOT_CHECK.search(body):
            result = (None, f"robots.txt answered with a bot check ('{_title(body)}')", "")
        elif _looks_like_html(ctype, body):
            # an ordinary web page (often a 'Not Found' page sent with status 200) holds no rules;
            # RFC 9309 reads it as allowing everything, as Google does
            rp.parse([])
            result = (rp, "", "")
        else:
            rp.parse(body.splitlines())
            result = (rp, "", body)
    _robots[key] = result
    return result


def check(url: str, purpose: str = "prices", fetch=_fetch_robots) -> None:
    """Raises Blocked unless the register and robots.txt allow reading this URL for this purpose."""
    def stop(why: str):
        msg = f"{host_of(url) or url}: {why}"
        if msg not in SKIPPED:
            SKIPPED.append(msg)
        raise Blocked(msg)

    if not url.lower().startswith("https://"):
        stop("not an https address")
    host = host_of(url)
    key, entry = entry_for(host)
    if entry is None:
        if not (purpose == "filing" and urlparse(url).path.lower().endswith(".pdf")):
            stop("not in the source register, so not read")
        decision = "public_filing"
    else:
        decision = entry.get("decision", "review")
    if purpose not in ALLOWS.get(decision, set()):
        stop(f"register decision is '{decision}', which does not allow '{purpose}'")
    rp, why, body = robots_for(url, fetch)
    if rp is None:
        stop(why)
    for agent in AGENTS:
        if not rp.can_fetch(agent, url):
            stop(f"robots.txt disallows this page for {agent}")
    if purpose in ("prices", "filing") and _content_signal(body).get("ai-input") == "no":
        stop("robots.txt Content-Signal says ai-input=no")
