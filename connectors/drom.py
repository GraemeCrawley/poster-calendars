"""DROM Taberna connector.

DROM's site moved to Webflow (Nov 2026). The old /events-9O8Cm listing is
gone and there is no standalone events page: the only listing is the
"#home-events-list" section on the homepage, which shows roughly the next
week (~20 events).

Each event links to /events/<slug>-YYYYMMDD-HHMM. We take the date and
24-hour start time from that slug (it carries the year, which the visible
card does not) and the title from the card. Late-night sets keep their
real calendar date (a 02:30 Saturday set is Saturday 02:30).

"To be announced" placeholder slots are skipped.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

import requests
from bs4 import BeautifulSoup

from .base import SourceConfig, build_payload, make_window, write_output

_BASE = "https://www.dromtaberna.com"
_SLUG_RE = re.compile(r"^/events/.+-(\d{8})-(\d{4})/?$")
_PLACEHOLDER_RE = re.compile(r"^\s*to be announced\s*$", re.I)


def _fetch(url: str) -> str:
    r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    return r.text


def fetch_events(cfg: SourceConfig, window_days: int) -> list[dict[str, Any]]:
    soup = BeautifulSoup(_fetch(cfg.url or _BASE + "/"), "html.parser")
    start_dt, end_dt = make_window(window_days)

    items = soup.select("#home-events-list .home_events-list_item")
    if not items:
        raise RuntimeError("DROM homepage has no #home-events-list items — site layout changed?")

    events: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in items:
        a = item.select_one('a[href^="/events/"]')
        if not a:
            continue
        href = str(a.get("href", ""))
        m = _SLUG_RE.match(href)
        if not m or href in seen:
            continue
        seen.add(href)

        dt = datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M")
        if not (start_dt <= dt.astimezone() < end_dt):
            continue

        title_tag = item.select_one(".home-events-list-artist")
        title = title_tag.get_text(" ", strip=True) if title_tag else str(a.get("aria-label", ""))
        if not title or _PLACEHOLDER_RE.match(title):
            continue
        desc_tag = item.select_one(".short-description")
        notes = desc_tag.get_text(" ", strip=True) if desc_tag else None

        events.append({
            "id": f"{cfg.id}:{dt:%Y%m%d-%H%M}:{len(events)}",
            "title": title,
            "start": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "end": None,
            "allDay": False,
            "location": cfg.name,
            "url": _BASE + href,
            "notes": notes or None,
        })

    if not seen:
        raise RuntimeError("DROM homepage listed no parseable /events/ links — slug format changed?")

    events.sort(key=lambda e: e["start"])
    return events


def run(cfg: SourceConfig, out_dir: str, window_days: int = 60) -> dict[str, Any]:
    events = fetch_events(cfg, window_days)
    payload = build_payload(events, cfg, window_days)
    write_output(payload, cfg, out_dir)
    return payload
