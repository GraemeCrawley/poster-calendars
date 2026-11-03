#!/usr/bin/env python3
"""Run configured connectors and write output/index.json.

Usage:
  python3 run_connectors.py
"""

from __future__ import annotations

import importlib
import json
import sys
from datetime import datetime
from pathlib import Path

from connectors.base import SourceConfig

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config" / "sources.json"
# Optional, untracked: per-machine overrides (e.g. {"outputDir": "/srv/poster/output"})
LOCAL_CONFIG_PATH = BASE_DIR / "config" / "local.json"


def get_connector(name: str):
    try:
        mod = importlib.import_module(f"connectors.{name}")
    except ModuleNotFoundError:
        raise SystemExit(f"Unknown connector: {name!r} — add connectors/{name}.py")
    if not hasattr(mod, "run"):
        raise SystemExit(f"Connector {name!r} is missing a run() function")
    return mod.run


def main():
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    if LOCAL_CONFIG_PATH.exists():
        cfg.update(json.loads(LOCAL_CONFIG_PATH.read_text(encoding="utf-8")))
    viewer = cfg.get("viewer", {})
    out_dir = cfg.get("outputDir") or str(BASE_DIR / "viewer" / "output")
    window_days = viewer.get("windowDays", 60)

    sources_out = []
    any_error = False
    for s in cfg.get("sources", []):
        if not s.get("enabled", True):
            continue

        run = get_connector(s["connector"])
        source_cfg = SourceConfig(
            id=s["id"],
            name=s["name"],
            url=s["url"],
            tz=s.get("tz", viewer.get("tz", "UTC")),
            label=s.get("label", s["name"]),
            color=s.get("color", ""),
        )
        print(f"Running connector {s['connector']!r} for {s['name']!r}…")
        entry = {
            "id": s["id"],
            "name": s["name"],
            "label": source_cfg.label,
            "color": source_cfg.color,
            "data": f"./{s['id']}/month.json",
            "poster": None,
            "updatedAt": None,
        }
        try:
            payload = run(source_cfg, out_dir, window_days)
            entry["updatedAt"] = payload["generatedAt"]
        except Exception as exc:
            print(f"  CONNECTOR ERROR [{s['connector']}]: {exc}", file=sys.stderr)
            entry["connectorError"] = str(exc)
            any_error = True
        sources_out.append(entry)

    index = {
        "version": 1,
        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "viewer": viewer,
        "sources": sources_out,
    }
    out = Path(out_dir)
    out.mkdir(exist_ok=True)
    (out / "index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")
    print(json.dumps(index, indent=2))

    if any_error:
        sys.exit(1)


if __name__ == "__main__":
    main()
