# Connectors

Each connector is a small module that fetches a venue/company calendar and outputs normalized events.

## Contract (v0)
A connector should produce:
- `output/<sourceId>/month.json` (normalized event data)

Later we’ll add a renderer step that produces `month.png` from the normalized JSON.

## Planned connectors
- `drom` — parses DROM Taberna /events page (custom HTML)
- `revue` — parses Revue Cinema calendar page (finds monthly PDF link, then extracts showtimes)
