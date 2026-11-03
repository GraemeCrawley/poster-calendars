"""Hot Docs Cinema connector.

The box office (boxoffice.hotdocs.ca) sits behind Incapsula WAF, which
blocks GET requests from non-browser clients. POST requests bypass the
check and return the real AgileTix page. We POST an empty body to the
listing URL to obtain session cookies, then re-POST to fetch the full
event list.

Each film is a div.ItemShow; each showing has a data-agl_date attribute
in "M/D/YY HH:MM P" format where P=PM and A=AM.
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

import requests
from bs4 import BeautifulSoup

from .base import SourceConfig, build_payload, make_window, write_output

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-CA,en;q=0.9",
}


_ATTEMPTS = 4
_RETRY_DELAY_S = 20


def _fetch(url: str) -> str:
    """POST for the listing, retrying with a fresh session if the WAF
    hands back a page without listings (happened ~half of nights in
    Oct–Nov 2026, silently producing an empty calendar). Raises after the
    last attempt so the previous good month.json is kept and the nightly
    healthcheck goes red."""
    last = ""
    for attempt in range(1, _ATTEMPTS + 1):
        session = requests.Session()
        session.headers.update(_HEADERS)
        try:
            r = session.post(url, data="", timeout=30)
            r.raise_for_status()
            if "ItemShow" in r.text:
                return r.text
            title = BeautifulSoup(r.text, "html.parser").title
            last = f"HTTP {r.status_code}, {len(r.text)} bytes, title={title.get_text(strip=True) if title else None!r}"
        except requests.RequestException as exc:
            last = str(exc)
        print(f"  hotdocs: attempt {attempt}/{_ATTEMPTS} got no listings ({last})", flush=True)
        if attempt < _ATTEMPTS:
            time.sleep(_RETRY_DELAY_S)
    raise RuntimeError(f"Hot Docs returned no listings after {_ATTEMPTS} attempts: {last}")


def _parse_agl_date(s: str) -> datetime | None:
    """Parse AgileTix date format: '5/8/26 06:30 P' → datetime."""
    try:
        s = s.strip().replace(" P", " PM").replace(" A", " AM")
        return datetime.strptime(s, "%m/%d/%y %I:%M %p")
    except Exception:
        return None


def fetch_events(cfg: SourceConfig, window_days: int) -> list[dict[str, Any]]:
    html = _fetch(cfg.url)
    soup = BeautifulSoup(html, "html.parser")
    start_dt, end_dt = make_window(window_days)

    events: list[dict[str, Any]] = []
    idx = 0

    for item in soup.find_all("div", class_="ItemShow"):
        title = item.get("data-agl_name") or ""
        title = title.strip()
        if not title:
            h3 = item.find("h3", class_="Name")
            if h3:
                title = h3.get_text(" ", strip=True)

        for showing in item.find_all("span", class_="Showing"):
            raw = showing.get("data-agl_date", "")
            dt = _parse_agl_date(raw)
            if not dt:
                continue
            aware = dt.astimezone()
            if not (start_dt <= aware < end_dt):
                continue
            events.append({
                "id": f"{cfg.id}:{raw}:{idx}",
                "title": title,
                "start": dt.strftime("%Y-%m-%d %H:%M:%S"),
                "end": None,
                "allDay": False,
                "location": cfg.name,
                "url": cfg.url,
                "notes": None,
            })
            idx += 1

    events.sort(key=lambda e: e["start"])
    return events


def run(cfg: SourceConfig, out_dir: str, window_days: int = 60) -> dict[str, Any]:
    events = fetch_events(cfg, window_days)
    payload = build_payload(events, cfg, window_days)
    write_output(payload, cfg, out_dir)
    return payload
