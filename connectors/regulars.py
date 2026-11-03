"""Regulars connector — generates events from recurrence rules in config/regulars.json.

Rule types:
  weekly:   "DayName HH:MM"
  biweekly: "DayName HH:MM"  (requires a "since": "YYYY-MM-DD" anchor)
  monthly:  "last DayName HH:MM"
"""

from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from .base import SourceConfig, build_payload, write_output

_DAYS = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
}

_CONFIG = Path(__file__).resolve().parent.parent / "config" / "regulars.json"


def _first_on_or_after(from_date: date, weekday: int) -> date:
    days_ahead = (weekday - from_date.weekday()) % 7
    return from_date + timedelta(days=days_ahead)


def _last_weekday_of_month(year: int, month: int, weekday: int) -> date:
    last_day = date(year + (month == 12), (month % 12) + 1, 1) - timedelta(days=1)
    days_back = (last_day.weekday() - weekday) % 7
    return last_day - timedelta(days=days_back)


def _parse_day_time(spec: str) -> tuple[int, time | None]:
    parts = spec.strip().split()
    weekday = _DAYS[parts[0].lower()]
    if len(parts) > 1:
        h, m = map(int, parts[1].split(":"))
        return weekday, time(h, m)
    return weekday, None


def _append(events: list, rule: dict, d: date, evt_time: time | None,
            tz: ZoneInfo, slug: str, exceptions: set[str]) -> None:
    date_str = d.isoformat()
    if date_str in exceptions:
        return
    if evt_time is not None:
        start_str = datetime.combine(d, evt_time, tzinfo=tz).strftime("%Y-%m-%d %H:%M:%S")
        all_day = False
    else:
        start_str = date_str + " 00:00:00"
        all_day = True
    events.append({
        "id": f"regulars:{slug}:{date_str}",
        "title": rule["title"],
        "start": start_str,
        "end": None,
        "allDay": all_day,
        "location": rule.get("location", ""),
        "url": rule.get("url", ""),
        "notes": rule.get("notes"),
    })


def fetch_events(cfg: SourceConfig, window_days: int) -> list[dict]:
    rules: list[dict] = json.loads(_CONFIG.read_text(encoding="utf-8"))
    tz = ZoneInfo(cfg.tz)
    start_date = datetime.now(tz).date()
    end_date = start_date + timedelta(days=window_days)

    events: list[dict] = []
    for rule in rules:
        exceptions: set[str] = set(rule.get("exceptions", []))
        slug_src = rule["title"] + "-" + rule.get("location", "")
        slug = "".join(c if c.isalnum() else "-" for c in slug_src.lower())[:32].strip("-")

        if "weekly" in rule:
            weekday, evt_time = _parse_day_time(rule["weekly"])
            cur = _first_on_or_after(start_date, weekday)
            while cur < end_date:
                _append(events, rule, cur, evt_time, tz, slug, exceptions)
                cur += timedelta(weeks=1)

        elif "biweekly" in rule:
            weekday, evt_time = _parse_day_time(rule["biweekly"])
            anchor = date.fromisoformat(rule["since"]) if "since" in rule else _first_on_or_after(start_date, weekday)
            cur = anchor
            while cur < start_date:
                cur += timedelta(weeks=2)
            while cur < end_date:
                _append(events, rule, cur, evt_time, tz, slug, exceptions)
                cur += timedelta(weeks=2)

        elif "monthly" in rule:
            parts = rule["monthly"].strip().split()
            ordinal, weekday = parts[0].lower(), _DAYS[parts[1].lower()]
            evt_time = None
            if len(parts) > 2:
                h, m = map(int, parts[2].split(":"))
                evt_time = time(h, m)
            year, month = start_date.year, start_date.month
            while True:
                if ordinal == "last":
                    d = _last_weekday_of_month(year, month, weekday)
                else:
                    break
                if d >= end_date:
                    break
                if d >= start_date:
                    _append(events, rule, d, evt_time, tz, slug, exceptions)
                month = month % 12 + 1
                if month == 1:
                    year += 1

    events.sort(key=lambda e: e["start"])
    return events


def run(cfg: SourceConfig, out_dir: str, window_days: int = 60) -> dict:
    events = fetch_events(cfg, window_days)
    payload = build_payload(events, cfg, window_days)
    write_output(payload, cfg, out_dir)
    return payload
