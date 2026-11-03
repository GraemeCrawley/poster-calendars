"""Revue Cinema connector.

Fetches the FullCalendar embedded `events: [...]` array from the calendar page.

The page contains a script like:

  events: [{"title": "...", "start": "YYYY-MM-DD HH:MM:SS", "url": "..."}, ...]
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any

import requests

from .base import SourceConfig, build_payload, make_window, write_output


def _fetch(url: str) -> str:
    r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    return r.text


def _parse_start(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace(" ", "T")).astimezone()
    except Exception:
        return None


def fetch_events(cfg: SourceConfig, window_days: int) -> list[dict[str, Any]]:
    html = _fetch(cfg.url)
    m = re.search(r"events:\s*(\[.*?\])\s*,\s*eventTimeFormat", html, flags=re.S)
    if not m:
        raise RuntimeError("Could not locate FullCalendar events array on page")

    start_dt, end_dt = make_window(window_days)
    raw = json.loads(m.group(1))
    filtered = [
        e for e in raw
        if (d := _parse_start(e.get("start")))
        and start_dt <= d < end_dt
        and "CLOSED FOR" not in (e.get("title") or "").upper()
    ]
    filtered.sort(key=lambda e: e.get("start", ""))

    return [
        {
            "id": f"{cfg.id}:{e.get('start')}:{i}",
            "title": e.get("title"),
            "start": e.get("start"),
            "end": e.get("end") or None,
            "allDay": False,
            "location": cfg.name,
            "url": e.get("url"),
            "notes": None,
        }
        for i, e in enumerate(filtered)
    ]


def run(cfg: SourceConfig, out_dir: str, window_days: int = 60) -> dict[str, Any]:
    events = fetch_events(cfg, window_days)
    payload = build_payload(events, cfg, window_days)
    write_output(payload, cfg, out_dir)
    return payload
