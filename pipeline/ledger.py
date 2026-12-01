"""The event log.

Every price, sale, fee change and transfer count is an event. Events are
append-only and hash-chained: each event's hash covers its own content plus
the previous event's hash, so nobody (including us) can quietly edit history.
Each week the build publishes the chain head and a Merkle root of that week's
events. Later, anchoring that root on a public chain (e.g. Base) proves the
record existed unaltered on that date. That is the bridge to tokenized titles.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVENTS = ROOT / "data" / "events.jsonl"

GENESIS = "0" * 64
HASHED_FIELDS = (
    "type", "class_uid", "club_id", "price", "currency", "posted", "observed",
    "source_id", "source_url", "listing_id", "includes_transfer_fee", "detail", "count", "fee",
)


def canonical(event: dict) -> str:
    body = {k: event.get(k) for k in HASHED_FIELDS if event.get(k) is not None}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def event_hash(event: dict, prev_hash: str) -> str:
    return hashlib.sha256((prev_hash + canonical(event)).encode()).hexdigest()


def load(path: Path = EVENTS) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def verify(events: list[dict]) -> bool:
    prev = GENESIS
    for e in events:
        if e.get("prev") != prev or e.get("hash") != event_hash(e, prev):
            return False
        prev = e["hash"]
    return True


def dedupe_key(e: dict) -> str:
    if e.get("type") == "quote":  # a broker's board price: one entry per price per board update
        return f"quote|{e['source_id']}|{e.get('listing_id')}|{e.get('price')}|{e.get('posted')}"
    if e.get("listing_id"):  # one advert, one entry per asking price (a price cut is a new entry)
        return f"{e['type']}|{e['source_id']}|{e['listing_id']}|{e.get('price')}"
    return "|".join(str(e.get(k)) for k in ("type", "class_uid", "club_id", "price", "posted", "source_id", "detail"))


def append(new_events: list[dict], path: Path = EVENTS) -> list[dict]:
    """Append events that are not already in the log. Returns the ones added."""
    events = load(path)
    seen = {dedupe_key(e) for e in events}
    prev = events[-1]["hash"] if events else GENESIS
    added = []
    with path.open("a") as f:
        for e in new_events:
            if dedupe_key(e) in seen:
                continue
            e = dict(e)
            e["seq"] = len(events) + len(added) + 1
            e["prev"] = prev
            e["hash"] = event_hash(e, prev)
            prev = e["hash"]
            seen.add(dedupe_key(e))
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
            added.append(e)
    return added


def merkle_root(hashes: list[str]) -> str | None:
    if not hashes:
        return None
    level = [bytes.fromhex(h) for h in hashes]
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        level = [hashlib.sha256(level[i] + level[i + 1]).digest() for i in range(0, len(level), 2)]
    return level[0].hex()
