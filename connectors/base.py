"""Shared types and output helpers for all connectors."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any


@dataclass
class SourceConfig:
    id: str
    name: str
    url: str
    tz: str
    label: str = ""
    color: str = ""


def make_window(window_days: int) -> tuple[datetime, datetime]:
    now = datetime.now().astimezone()
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return start, start + timedelta(days=window_days)


def build_payload(events: list[dict], cfg: SourceConfig, window_days: int) -> dict[str, Any]:
    start_dt, end_dt = make_window(window_days)
    return {
        "version": 1,
        "source": {"id": cfg.id, "name": cfg.name, "label": cfg.label, "color": cfg.color},
        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "range": {
            "tz": cfg.tz,
            "start": start_dt.isoformat(timespec="seconds"),
            "end": end_dt.isoformat(timespec="seconds"),
            "days": window_days,
        },
        "events": events,
        "warnings": [],
    }


def write_output(payload: dict, cfg: SourceConfig, out_dir: str) -> None:
    out = Path(out_dir) / cfg.id
    out.mkdir(parents=True, exist_ok=True)
    (out / "month.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
