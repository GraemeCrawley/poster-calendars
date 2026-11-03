# Poster Calendars — Spec (v0)

## User story
I have a Raspberry Pi mounted display on a wall. It should show calendars from multiple venues/companies. Every 5 minutes it rotates to a different calendar. Each calendar shows the coming month’s events.

## Requirements
### R1 — Viewer
- A static site optimized for a Raspberry Pi kiosk browser.
- Fixed layout/size (targeting a single screen resolution; later expand).
- Rotates to the next calendar every 5 minutes.
- Shows:
  - month view (grid)
  - event titles on appropriate days (or a side list if density is high)
  - source name
  - last updated timestamp

### R2 — Connectors
- Modular per-source fetch/transform.
- Config-driven: a connector reads a URL + optional flags.
- Connector output must adhere to a common event schema.

### R3 — Scheduling
- Connectors run on a schedule (initially daily) to refresh the next month.
- Viewer does not fetch third-party sites directly.

### R4 — Hosting
- Output is served as static assets (HTML/CSS/JS + PNG/JSON).

## Data model
### Source config (`config/sources.json`)
```json
{
  "sources": [
    {
      "id": "example-venue",
      "name": "Example Venue",
      "connector": "ics",
      "url": "https://example.com/calendar.ics",
      "tz": "America/Toronto",
      "enabled": true
    }
  ],
  "viewer": {
    "rotateSeconds": 300
  }
}
```

### Normalized event schema (`output/<id>/month.json`)
```json
{
  "version": 1,
  "source": {
    "id": "example-venue",
    "name": "Example Venue"
  },
  "generatedAt": "2026-04-21T16:00:00-04:00",
  "range": {
    "month": "2026-05",
    "tz": "America/Toronto"
  },
  "events": [
    {
      "id": "stable-id",
      "title": "Band Name",
      "start": "2026-05-10T19:00:00-04:00",
      "end": "2026-05-10T22:00:00-04:00",
      "allDay": false,
      "location": "123 St, Toronto",
      "url": "https://...",
      "notes": "optional"
    }
  ]
}
```

### Viewer index (`output/index.json`)
```json
{
  "version": 1,
  "generatedAt": "...",
  "sources": [
    {
      "id": "example-venue",
      "name": "Example Venue",
      "poster": "./example-venue/month.png",
      "data": "./example-venue/month.json",
      "updatedAt": "..."
    }
  ]
}
```

## Connector types (v0)
- `ics`: fetch .ics and parse events
- `html-scrape`: fetch a web page and extract events (bespoke per venue)
- `json`: fetch JSON API if available

## Rendering (v0)
- Render `month.png` using HTML + headless browser OR a pure-python renderer.
- Prefer deterministic layout and font embedding.

## Future enhancements
- Per-source styling/theme
- Multiple screen sizes / orientations
- QR codes per event
- “Today highlight”
- Caching + diffing (only rerender when events change)
