const OUT_INDEX = "./output/index.json";
const DOW = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

const $ = (id) => document.getElementById(id);

function hexToRgba(hex, alpha) {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${n>>16&255},${n>>8&255},${n&255},${alpha})`;
}

function fmtUpdated(iso) {
  if (!iso) return "";
  try {
    return `Updated ${new Date(iso).toLocaleString()}`;
  } catch {
    return `Updated ${iso}`;
  }
}

const urlDate = new URLSearchParams(location.search).get("date");
const baseDate = urlDate ? new Date(urlDate + "T00:00:00") : new Date();

function daysFromNow(n) {
  const d = new Date(baseDate);
  d.setHours(0, 0, 0, 0);
  d.setDate(d.getDate() + n);
  return d;
}

function normalizeTitle(t) {
  return (t || "").replace(/\s+/g, " ").trim();
}

function parseStart(s) {
  if (!s) return null;
  const d = new Date(s.replace(" ", "T"));
  return isNaN(d.getTime()) ? null : d;
}

function localDateKey(d) {
  return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`;
}

function groupEventsByDate(events) {
  const map = new Map();
  for (const e of events) {
    const d = parseStart(e.start);
    if (!d) continue;
    const key = localDateKey(d);
    if (!map.has(key)) map.set(key, []);
    map.get(key).push({
      time: d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })
            .toLowerCase().replace("am", "a").replace("pm", "p"),
      title: normalizeTitle(e.title),
      location: e.location || "",
      start: e.start,
      sourceId: e.sourceId,
    });
  }
  for (const arr of map.values()) arr.sort((a, b) => a.start < b.start ? -1 : 1);
  return map;
}

function buildEventEl(ev, sourceMeta) {
  const pres = sourceMeta[ev.sourceId];
  const row = document.createElement("div");
  row.className = "event";
  if (pres?.color) {
    row.style.background = hexToRgba(pres.color, 0.22);
    row.style.borderColor = hexToRgba(pres.color, 0.55);
  }

  const title = document.createElement("div");
  title.className = "title";
  const MAX_CHARS = 62;
  const raw = ev.title.length > MAX_CHARS ? ev.title.slice(0, MAX_CHARS).trimEnd() + "…" : ev.title;
  const words = raw.split(" ");
  const lastWord = words.pop();

  const timeSpan = document.createElement("span");
  timeSpan.className = "time";
  timeSpan.textContent = ev.time;
  if (pres?.color) timeSpan.style.color = pres.color;

  title.appendChild(timeSpan);
  title.appendChild(document.createTextNode(" " + (words.length ? words.join(" ") + " " : "") + lastWord));
  row.appendChild(title);

  if (ev.sourceId === "regulars" && ev.location) {
    const loc = document.createElement("div");
    loc.className = "loc";
    loc.textContent = ev.location;
    row.appendChild(loc);
  }

  return row;
}

function renderGrid(target, { startDate, eventsByDate, sourceMeta }) {
  target.innerHTML = "";

  const today = daysFromNow(0);

  for (let i = 0; i < 15; i++) {
    const d = new Date(startDate);
    d.setDate(startDate.getDate() + i);
    d.setHours(0, 0, 0, 0);

    const cell = document.createElement("div");
    cell.className = "cell";
    if (d.getTime() === today.getTime()) cell.classList.add("today");
    if (d.getMonth() !== startDate.getMonth()) cell.classList.add("new-month");

    const dn = document.createElement("div");
    dn.className = "daynum";
    const dowName = DOW[d.getDay()];
    if ([5, 6, 0].includes(d.getDay())) {
      dn.innerHTML = `<span class="dow-weekend">${d.getDate()} ${dowName}</span>`;
    } else {
      dn.textContent = `${d.getDate()} ${dowName}`;
    }

    const list = document.createElement("div");
    list.className = "events";

    const events = eventsByDate.get(localDateKey(d)) || [];
    const maxPerDay = 5;
    for (const ev of events.slice(0, maxPerDay)) {
      list.appendChild(buildEventEl(ev, sourceMeta));
    }
    if (events.length > maxPerDay) {
      const more = document.createElement("div");
      more.className = "event";
      more.innerHTML = `<div class="title" style="color:var(--muted)">+${events.length - maxPerDay} more…</div>`;
      list.appendChild(more);
    }

    cell.appendChild(dn);
    cell.appendChild(list);
    target.appendChild(cell);
  }
}

async function loadJson(url) {
  const r = await fetch(url, { cache: "no-store" });
  if (!r.ok) throw new Error(`${url} → ${r.status}`);
  return r.json();
}

async function main() {
  const status = $("status");
  const grid = $("grid");

  const index = await loadJson(OUT_INDEX);
  const sources = index.sources || [];
  if (!sources.length) { status.textContent = "No sources configured."; return; }

  const ageHours = (Date.now() - new Date(index.generatedAt).getTime()) / 3_600_000;
  if (ageHours > 36) document.querySelector(".header").dataset.stale = "1";

  const sourceMeta = Object.fromEntries(
    sources.map(s => [s.id, { label: s.label || s.name, color: s.color || "#60a5fa" }])
  );

  // Preload all source data (skip sources whose connector already failed)
  const sourceData = {};
  for (const s of sources) {
    if (s.connectorError) continue;
    sourceData[s.id] = await loadJson(`./output/${s.id}/month.json`);
  }

  // shown = which sources are currently rendered on the grid
  const shown = new Set([sources[0].id]);

  function render() {
    const startDate = daysFromNow(0);
    const endDate = daysFromNow(15);

    const allEvents = [];
    for (const id of shown) {
      for (const e of (sourceData[id]?.events || [])) {
        const d = parseStart(e.start);
        if (d && d >= startDate && d < endDate) allEvents.push({ ...e, sourceId: id });
      }
    }

    const eventsByDate = groupEventsByDate(allEvents);
    renderGrid(grid, { startDate, eventsByDate, sourceMeta });

    const labels = sources.filter(s => shown.has(s.id)).map(s => sourceMeta[s.id].label);
    const failed = sources.filter(s => shown.has(s.id) && s.connectorError);
    const warnPart = failed.length
      ? ` ⚠ ${failed.map(s => sourceMeta[s.id].label).join(", ")} failed to refresh`
      : "";
    status.textContent = `Showing ${labels.join(" + ")} (${allEvents.length} events in next 15 days) • Rotates every ${index.viewer?.rotateSeconds || 300}s${warnPart}`;

    const latest = sources
      .filter(s => shown.has(s.id))
      .map(s => sourceData[s.id]?.generatedAt)
      .filter(Boolean)
      .sort().at(-1);
    $("updated").textContent = fmtUpdated(latest);
  }

  function updateChips() {
    for (const s of sources) {
      const chip = $(`chip-${s.id}`);
      if (!chip) continue;
      chip.classList.toggle("off", !shown.has(s.id));
    }
  }

  // Build legend once
  const legend = $("legend");
  for (const s of sources) {
    const pres = sourceMeta[s.id];
    const chip = document.createElement("button");
    chip.type = "button";
    chip.id = `chip-${s.id}`;
    chip.className = "chip";
    chip.style.setProperty("--chip", pres.color);
    chip.style.borderColor = hexToRgba(pres.color, 0.55);
    chip.style.background = hexToRgba(pres.color, 0.14);
    chip.innerHTML = `<span class="dot"></span><span class="label">${pres.label}</span>`;
    chip.onclick = () => {
      shown.has(s.id) ? shown.delete(s.id) : shown.add(s.id);
      updateChips();
      render();
    };
    legend.appendChild(chip);
  }

  $("source").textContent = "Events";
  updateChips();
  render();

  let currentIdx = 0;
  const rotateSeconds = index.viewer?.rotateSeconds || 300;

  setInterval(() => {
    currentIdx = (currentIdx + 1) % sources.length;
    shown.clear();
    shown.add(sources[currentIdx].id);
    updateChips();
    render();
  }, rotateSeconds * 1000);
}

main().catch(e => { $("status").textContent = `Error: ${e.message}`; });
