"""JSON state store persisted to an orphan git branch."""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

STATE_FILE = Path(os.getenv("STATE_FILE", "state/seen.json"))
UTC = timezone.utc

REJECT_TTL_DAYS = 7
POST_TTL_DAYS = 120


def _now() -> datetime:
    return datetime.now(UTC)


def load() -> dict:
    if not STATE_FILE.exists():
        return {}
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    tmp.replace(STATE_FILE)


def _parse(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def prune(state: dict) -> int:
    now = _now()
    kept = {}
    for key, entry in state.items():
        if not isinstance(entry, dict):
            continue
        stamp = _parse(entry.get("at"))
        if stamp is None:
            continue
        ttl = POST_TTL_DAYS if entry.get("status") == "posted" else REJECT_TTL_DAYS
        if now - stamp < timedelta(days=ttl):
            kept[key] = entry
    removed = len(state) - len(kept)
    state.clear()
    state.update(kept)
    return removed
def seen_urls(state: dict) -> set[str]:
    return {
        entry["url"]
        for entry in state.values()
        if isinstance(entry, dict)
        and entry.get("status") in ("posted", "rejected")
        and entry.get("url")
    }


def remember(state: dict, key: str, url: str, status: str) -> None:
    state[key] = {"url": url, "status": status, "at": _now().isoformat()}


def is_posted(state: dict, course_id: str) -> bool:
    return state.get(f"id:{course_id}", {}).get("status") == "posted"
