"""Approve held items: moves every entry in data/review.jsonl into the ledger.
Delete any line you reject from review.jsonl first, then run this."""
import json
from pathlib import Path

from ledger import append

QUEUE = Path(__file__).resolve().parent.parent / "data" / "review.jsonl"
if QUEUE.exists():
    items = [json.loads(l) for l in QUEUE.read_text().splitlines() if l.strip()]
    for i in items:
        i.pop("held_on", None)
    print(f"approved {len(append(items))} entries")
    QUEUE.write_text("")
