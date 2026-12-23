/* Companion for Dawarich – map card
 * type: custom:dawarich-map-card
 * options: title ("" hides it, the day navigation stays), config_entry_id, height (px, default 320), show_visits (default true), days (1-14, default 7)
 * Draws the routes (tracks) and visits of one day on Home Assistant's own map.
 */
const CARD_VERSION = "2026.12.13";
const DOMAIN = "dawarich_companion";
const MODE_COLORS = {
  driving: "#0a84ff", car: "#0a84ff", walking: "#34a866", running: "#34a866", cycling: "#f59e0b",
  train: "#8b5cf6", subway: "#8b5cf6", tram: "#8b5cf6", bus: "#14b8a6", flying: "#e5484d", boat: "#06b6d4",
};
const MAX_POINTS = 250;

const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

let mapReady = null;
const ensureMap = () => {
  if (customElements.get("ha-map")) return Promise.resolve(true);
  if (!mapReady) {
    mapReady = (async () => {
      try {
        // Loading the built-in map card defines <ha-map>.
        const helpers = await window.loadCardHelpers();
        helpers.createCardElement({ type: "map", entities: [] });
        await Promise.race([customElements.whenDefined("ha-map"), new Promise((r) => setTimeout(r, 8000))]);
      } catch (e) {
        /* fall back to the plain drawing */
      }
      return !!customElements.get("ha-map");
    })();
  }
  return mapReady;
};

/** GeoJSON LineString / MultiLineString coordinates -> [[lat, lon], ...] */
const toLatLon = (coords) => {
  if (!Array.isArray(coords) || !coords.length) return [];
  const flat = Array.isArray(coords[0][0]) ? coords.flat() : coords;
  const pts = flat.filter((c) => Array.isArray(c) && c.length >= 2 && isFinite(c[0]) && isFinite(c[1])).map((c) => [Number(c[1]), Number(c[0])]);
  if (pts.length <= MAX_POINTS) return pts;
  const step = (pts.length - 1) / (MAX_POINTS - 1);
  return Array.from({ length: MAX_POINTS }, (_, i) => pts[Math.round(i * step)]);
};

class DawarichMapCard extends HTMLElement {
  setConfig(config) {
    this._config = { height: 320, show_visits: true, days: 7, ...config };
    this._day = 0;
    this._cache = {};
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this._render();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (this._map) this._map.hass = hass;
    if (first) this._load();
  }

  getCardSize() {
    return Math.ceil((this._config?.height || 320) / 50) + 2;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: Math.ceil((this._config?.height || 320) / 56) + 2, min_rows: 4 };
  }

  static getStubConfig() {
    return { height: 320 };
  }

  _lang() {
    return (this._hass?.locale?.language || this._hass?.language || "en").startsWith("de") ? "de" : "en";
  }

  _t(key) {
    const T = {
      de: { title: "Karte", today: "Heute", yesterday: "Gestern", loading: "Lade …", empty: "Keine Wege an diesem Tag.", error: "Daten konnten nicht geladen werden", routes: "Wege", visits: "Besuche", km: "km", nomap: "Karte nicht verfügbar – vereinfachte Ansicht" },
      en: { title: "Map", today: "Today", yesterday: "Yesterday", loading: "Loading …", empty: "No routes on this day.", error: "Could not load data", routes: "Routes", visits: "Visits", km: "km", nomap: "Map not available – simplified view" },
    };
    return T[this._lang()][key];
  }

  _dayStart(offset) {
    const d = new Date();
    d.setHours(0, 0, 0, 0);
    d.setDate(d.getDate() - offset);
    return d;
  }

  async _call(service, data) {
    const service_data = { ...data };
    if (this._config.config_entry_id) service_data.config_entry_id = this._config.config_entry_id;
    const res = await this._hass.callWS({ type: "call_service", domain: DOMAIN, service, service_data, return_response: true });
    return res.response || {};
  }

  async _load(force) {
    const day = this._day;
    if (!force && this._cache[day] && (day > 0 || Date.now() - this._cache[day].t < 120000)) return this._render();
    this._loading = true;
    this._error = false;
    this._render();
    const start = this._dayStart(day);
    const end = new Date(start.getTime() + 86400000);
    try {
      const [tr, vi] = await Promise.all([
        this._call("get_tracks", { start: start.toISOString(), end: end.toISOString() }),
        this._config.show_visits ? this._call("get_visits", { start: new Date(start.getTime() - 3 * 86400000).toISOString(), end: end.toISOString() }) : Promise.resolve({ visits: [] }),
      ]);
      this._cache[day] = { t: Date.now(), tracks: tr.tracks || [], visits: (vi.visits || []).filter((v) => v.status !== "declined" && (!v.end || new Date(v.end) > start)) };
    } catch (e) {
      this._error = true;
    }
    this._loading = false;
    if (day === this._day) this._render();
  }

  _label(offset) {
    if (offset === 0) return this._t("today");
    if (offset === 1) return this._t("yesterday");
    return this._dayStart(offset).toLocaleDateString(this._lang() === "de" ? "de-DE" : "en-GB", { weekday: "short", day: "numeric", month: "short" });
  }

  _paths(data) {
    const paths = [];
    for (const t of data.tracks) {
      const pts = toLatLon(t.coordinates);
      if (pts.length < 2) continue;
      const fl = t.flight && t.flight.from && t.flight.to ? `${t.flight.from} → ${t.flight.to} · ` : "";
      const tip = `${t.mode_emoji || ""} ${fl}${t.distance_km != null ? t.distance_km.toLocaleString() + " km" : ""}`.trim();
      paths.push({ color: MODE_COLORS[t.mode] || "#64748b", points: pts.map((p) => ({ point: p, timestamp: new Date(t.start), tooltip: tip })) });
    }
    for (const v of data.visits) {
      if (v.latitude == null || v.longitude == null) continue;
      paths.push({ color: v.status === "suggested" ? "#f59e0b" : "#0f172a", points: [{ point: [v.latitude, v.longitude], timestamp: new Date(v.start), tooltip: v.short_name || v.name || "" }] });
    }
    return paths;
  }

  _svg(data) {
    const all = [];
    const lines = data.tracks.map((t) => ({ c: MODE_COLORS[t.mode] || "#64748b", p: toLatLon(t.coordinates) })).filter((l) => l.p.length > 1);
    lines.forEach((l) => all.push(...l.p));
    const dots = data.visits.filter((v) => v.latitude != null).map((v) => [v.latitude, v.longitude]);
    all.push(...dots);
    if (!all.length) return "";
    const lats = all.map((p) => p[0]);
    const lons = all.map((p) => p[1]);
    const [a, b, c, d] = [Math.min(...lats), Math.max(...lats), Math.min(...lons), Math.max(...lons)];
    const k = Math.cos(((a + b) / 2) * Math.PI / 180);
    const w = Math.max((d - c) * k, 1e-4);
    const h = Math.max(b - a, 1e-4);
    const s = 280 / Math.max(w, h);
    const X = (lon) => 20 + (lon - c) * k * s + (280 - w * s) / 2;
    const Y = (lat) => 20 + (b - lat) * s + (280 - h * s) / 2;
    return `<svg viewBox="0 0 320 320" class="svg">${lines.map((l) => `<polyline fill="none" stroke="${l.c}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" points="${l.p.map((p) => X(p[1]).toFixed(1) + "," + Y(p[0]).toFixed(1)).join(" ")}"/>`).join("")}${dots.map((p) => `<circle cx="${X(p[1]).toFixed(1)}" cy="${Y(p[0]).toFixed(1)}" r="5" fill="var(--primary-text-color)"/>`).join("")}</svg>`;
  }

  /** Newest Dawarich point from the "Last point" sensor (it carries tracker_id and coordinates). */
  _lastPosition() {
    const states = (this._hass && this._hass.states) || {};
    const s = Object.values(states).find(
      (x) => x.entity_id.startsWith("sensor.") && x.attributes && x.attributes.tracker_id !== undefined && x.attributes.latitude != null && x.attributes.longitude != null
    );
    return s ? [Number(s.attributes.latitude), Number(s.attributes.longitude)] : null;
  }

  /** <ha-map> auto-fits only to entities, so ask it to fit the routes and visits (its public fitBounds). */
  _fit(paths) {
    const map = this._map;
    const pts = paths.flatMap((p) => p.points.map((x) => x.point));
    if (!map) return;
    if (!pts.length) {
      // nothing on this day: show the last known position instead of home
      const last = this._lastPosition();
      if (last && typeof map.setView === "function") map.setView(last, 13);
      else if (map.fitMap) map.fitMap();
      return;
    }
    const go = () => {
      if (typeof map.fitBounds === "function") return map.fitBounds(pts, { zoom: 16, pad: 0.15 });
      // fallback: at least centre on the day's last position
      const last = pts[pts.length - 1];
      if (typeof map.setView === "function") map.setView(last, 14);
      else if (map.leafletMap) map.leafletMap.setView(last, 14);
    };
    go();
    // again once the map has loaded and laid out (older frontends fit to home after loading)
    setTimeout(go, 900);
    setTimeout(go, 2500);
  }

  async _render() {
    if (!this.shadowRoot || !this._config) return;
    const data = this._cache[this._day];
    const km = data ? data.tracks.reduce((s, t) => s + (t.distance_km || 0), 0) : 0;
    const days = Math.min(Math.max(Number(this._config.days) || 7, 1), 14);
    const h = Number(this._config.height) || 320;
    if (!this._root) {
      this.shadowRoot.innerHTML = `<style>
        :host { display:block; width:100%; }
        ha-card { padding:16px; overflow:hidden; }
        .hd { display:flex; align-items:center; gap:8px; margin-bottom:12px; }
        .hd h2 { flex:1; margin:0; font-size:17px; font-weight:650; letter-spacing:-.01em; }
        .nav { display:flex; align-items:center; gap:2px; }
        .nav button { border:none; background:none; color:var(--primary-text-color); font:inherit; cursor:pointer; width:32px; height:32px; border-radius:10px; font-size:18px; line-height:1; }
        .nav button:disabled { opacity:.3; cursor:default; }
        .nav button:not(:disabled):hover { background:var(--secondary-background-color, rgba(127,127,127,.12)); }
        .nav span { min-width:92px; text-align:center; font-size:13px; font-weight:600; }
        .mp { position:relative; border-radius:16px; overflow:hidden; background:var(--secondary-background-color, rgba(127,127,127,.08)); }
        ha-map { display:block; height:100%; }
        .msg { position:absolute; inset:0; display:flex; align-items:center; justify-content:center; font-size:13px; color:var(--secondary-text-color); pointer-events:none; text-align:center; padding:12px; }
        .svg { width:100%; height:100%; }
        .ft { display:flex; flex-wrap:wrap; gap:6px; margin-top:12px; font-size:12px; color:var(--secondary-text-color); align-items:center; }
        .ft b { color:var(--primary-text-color); font-size:14px; margin-right:2px; }
        .ch { padding:4px 10px; border-radius:999px; background:var(--secondary-background-color, rgba(127,127,127,.1)); color:var(--primary-text-color); max-width:180px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
        .sp { flex:1; }
      </style><ha-card><div class="hd"><h2></h2><div class="nav"><button class="pv" aria-label="previous">‹</button><span></span><button class="nx" aria-label="next">›</button></div></div><div class="mp"></div><div class="ft"></div></ha-card>`;
      this._root = this.shadowRoot;
      this._root.querySelector(".pv").addEventListener("click", () => { if (this._day < days - 1) { this._day += 1; this._load(); } });
      this._root.querySelector(".nx").addEventListener("click", () => { if (this._day > 0) { this._day -= 1; this._load(); } });
    }
    const r = this._root;
    r.querySelector("h2").textContent = this._config.title ?? this._t("title");
    r.querySelector(".hd").style.marginTop = this._config.title === "" ? "-6px" : "";
    r.querySelector(".nav span").textContent = this._label(this._day);
    r.querySelector(".pv").disabled = this._day >= days - 1;
    r.querySelector(".nx").disabled = this._day === 0;
    const mp = r.querySelector(".mp");
    mp.style.height = `${h}px`;
    const ok = await ensureMap();
    if (data !== this._cache[this._day]) return; // a newer render took over
    const paths = data ? this._paths(data) : [];
    let msg = "";
    if (this._error) msg = this._t("error");
    else if (this._loading && !data) msg = this._t("loading");
    else if (data && !paths.length) msg = this._t("empty");
    if (ok) {
      if (!this._map) {
        mp.innerHTML = "";
        this._map = document.createElement("ha-map");
        this._map.hass = this._hass;
        mp.appendChild(this._map);
        this._msg = document.createElement("div");
        this._msg.className = "msg";
        mp.appendChild(this._msg);
      }
      this._map.autoFit = false;
      this._map.entities = [];
      this._map.paths = paths;
      this._fit(paths);
      this._msg.textContent = msg;
    } else {
      mp.innerHTML = (data ? this._svg(data) : "") + `<div class="msg">${esc(msg || (data && paths.length ? "" : ""))}</div>`;
      if (data && paths.length) mp.insertAdjacentHTML("beforeend", `<div class="msg" style="align-items:flex-end;font-size:11px">${esc(this._t("nomap"))}</div>`);
    }
    const names = data ? [...new Set(data.visits.map((v) => v.short_name || v.name).filter(Boolean))] : [];
    r.querySelector(".ft").innerHTML = data
      ? `<span><b>${km.toLocaleString(this._lang() === "de" ? "de-DE" : "en-GB", { maximumFractionDigits: 1 })}</b>${this._t("km")}</span><span>·</span><span><b>${data.tracks.length}</b>${esc(this._t("routes"))}</span><span class="sp"></span>${names.slice(0, 4).map((n) => `<span class="ch">${esc(n)}</span>`).join("")}`
      : "";
  }
}

if (!customElements.get("dawarich-map-card")) {
  customElements.define("dawarich-map-card", DawarichMapCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "dawarich-map-card",
    name: "Dawarich Map",
    description: "Routes and visits of a day on the map, from Companion for Dawarich",
    preview: false,
  });
}
