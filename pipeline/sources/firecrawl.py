"""Thin Firecrawl client. Needs FIRECRAWL_API_KEY in the environment.

Firecrawl renders pages that block simple requests and can return structured
JSON from a schema, which keeps the source adapters short. Every page goes
through gate.check first (source register + robots.txt, read fresh each run).
"""
from __future__ import annotations

import json
import os
import time
import urllib.request

from sources import gate

API = "https://api.firecrawl.dev/v2"


def _post(path: str, body: dict, retries: int = 2) -> dict:
    key = os.environ.get("FIRECRAWL_API_KEY")
    if not key:
        raise RuntimeError("FIRECRAWL_API_KEY is not set")
    req = urllib.request.Request(API + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read())
        except Exception:
            if attempt == retries:
                raise
            time.sleep(5 * (attempt + 1))
    return {}


def scrape_json(url: str, schema: dict, prompt: str, purpose: str = "prices") -> dict:
    gate.check(url, purpose)  # raises gate.Blocked if the register or robots.txt says no
    res = _post("/scrape", {"url": url, "maxAge": 0, "onlyMainContent": True,
                            "formats": [{"type": "json", "schema": schema, "prompt": prompt}]})
    return (res.get("data") or {}).get("json") or {}


def scrape_markdown(url: str, pdf: bool = False, purpose: str = "prices") -> str:
    gate.check(url, purpose)
    body = {"url": url, "maxAge": 0, "formats": ["markdown"]}
    if pdf:
        body["parsers"] = ["pdf"]
    res = _post("/scrape", body)
    return (res.get("data") or {}).get("markdown") or ""


def search(query: str, limit: int = 10) -> list[dict]:
    res = _post("/search", {"query": query, "limit": limit, "sources": ["web"]})
    data = res.get("data") or {}
    return data.get("web") or (data if isinstance(data, list) else [])
