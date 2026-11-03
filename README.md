# Poster Calendars

A wall-display events calendar. Small Python "connectors" scrape venue
websites each night into a common JSON format, and a static web page shows
the next 15 days as a grid, rotating between venues every few minutes.
It was built for a Raspberry Pi kiosk screen, and it also works as a phone
home-screen app.

![Calendar view on a desktop screen, showing Revue Cinema's next 15 days](docs/screenshots/desktop.png)

<p>
  <img src="docs/screenshots/phone.png" width="260" alt="The same calendar on a phone">
  &nbsp;
  <img src="docs/screenshots/desktop-combined.png" width="540" alt="Two venues shown together, each in its own colour">
</p>

*Left: the phone view. Right: tap venue chips to show several venues at once,
each in its own colour. Otherwise the display rotates to the next venue every
5 minutes.*

Included connectors (all Toronto):

| Connector | Source |
|---|---|
| `revue` | Revue Cinema calendar |
| `drom` | DROM Taberna homepage listing (only about a week ahead) |
| `hotdocs` | Hot Docs Cinema box office |
| `regulars` | Recurring weekly/monthly events from `config/regulars.json` |

## Run it

```bash
pip install -r requirements.txt
python run_connectors.py              # writes viewer/output/
python -m http.server -d viewer 8000  # open http://localhost:8000
```

Schedule `run_connectors.py` nightly (cron or similar). It exits non-zero if any
connector fails. The failing venue keeps its last good data, so a single broken
site doesn't blank the display.

## Configure

- `config/sources.json` lists the venues, their colours and the viewer settings
  (`rotateSeconds`, `windowDays`).
- `config/local.json` is optional and untracked. It holds per-machine overrides,
  for example `{"outputDir": "/srv/www/poster/output"}` to write straight into
  your web server's folder.

## Add a venue

1. Create `connectors/<name>.py` with `run(cfg, out_dir, window_days)`. Copy an
   existing connector and use `connectors/base.py` to build and write the
   payload.
2. Add an entry to `config/sources.json` with `"connector": "<name>"`.
3. Run `python run_connectors.py` and check the result in the viewer.

Scrapers break when a venue redesigns its site. Each connector raises a clear
error when it finds no listings, so it doesn't quietly publish an empty
calendar.

## Layout

```
connectors/   one scraper per venue (+ base.py helpers)
config/       sources.json, regulars.json
viewer/       static display page (index.html, app.js, style.css, PWA files)
docs/SPEC.md  output format spec
```

## License

MIT. See [LICENSE](LICENSE).
