/* Companion for Dawarich – year card
 * type: custom:dawarich-year-card
 * options:
 *   title            optional heading
 *   header           false hides the heading row (to put the card under your own heading)
 *   year             fixed year (default: current year, the picker can switch)
 *   show_year_picker true/false (default true)
 *   sections         list, default all: summary, months, heatmap, passport, travel, flights, records, on_this_day
 *   config_entry_id  only with several Dawarich accounts
 */
(() => {
const CARD_VERSION = "2026.12.12";
const DOMAIN = "dawarich_companion";
const ALL = ["summary", "months", "heatmap", "passport", "travel", "flights", "records", "on_this_day"];
const PAL = ["#0a84ff", "#f59e0b", "#8b5cf6", "#14b8a6", "#ef4444", "#6366f1", "#84cc16", "#06b6d4", "#a16207"];
const MODES = { driving: ["mdi:car", "#0a84ff"], cycling: ["mdi:bike", "#34a866"], walking: ["mdi:walk", "#f59e0b"], running: ["mdi:run", "#e20074"], flying: ["mdi:airplane", "#8b5cf6"], train: ["mdi:train", "#14b8a6"], bus: ["mdi:bus", "#06b6d4"], unknown: ["mdi:map-marker-path", "#94a3b8"] };
const T = {
  en: { title: "Year in review", loading: "Loading …", error: "Could not load data", km: "Kilometres", countries: "Countries", cities: "Cities", active: "Days on the move", earth: "of Earth's circumference", yoy: "distance vs. last year", months: "Months", heatmap: "Every day", less: "less", more: "more", passport: "Passport", days: "days", day: "day", new: "new", firstTime: "First time", travel: "How you travel", hours: "h", topPlaces: "Most time spent in", records: "Records", farthest: "Farthest day", busiest: "Busiest month", streak: "Longest streak", bestYear: "Best year", mostCountries: "Most countries", allTime: "All time", otd: "On this day", yearsAgo: (n) => (n === 1 ? "1 year ago" : `${n} years ago`), noOtd: "Nothing recorded on this date in earlier years.", morning: "Morning", afternoon: "Afternoon", evening: "Evening", night: "Night", empty: "No data for this year.", co2: "CO₂ estimate", co2Note: "estimated from time per travel mode", co2NoteF: "flights with their real distance, the rest estimated", tod: "Time of day", flights: "Flights", flightN: (n) => (n === 1 ? "1 flight" : `${n} flights`), kg: "kg", t: "t", modes: { driving: "Car", cycling: "Bike", walking: "Walk", running: "Run", flying: "Flight", train: "Train", bus: "Bus", unknown: "Other" } },
  de: { title: "Jahresrückblick", loading: "Lade …", error: "Daten konnten nicht geladen werden", km: "Kilometer", countries: "Länder", cities: "Städte", active: "Tage in Bewegung", earth: "des Erdumfangs", yoy: "Strecke zum Vorjahr", months: "Monate", heatmap: "Jeder Tag", less: "weniger", more: "mehr", passport: "Länderpass", days: "Tage", day: "Tag", new: "neu", firstTime: "Zum ersten Mal", travel: "So bist du unterwegs", hours: "Std.", topPlaces: "Meiste Zeit verbracht in", records: "Rekorde", farthest: "Weitester Tag", busiest: "Stärkster Monat", streak: "Längste Serie", bestYear: "Bestes Jahr", mostCountries: "Meiste Länder", allTime: "Alle Jahre", otd: "Heute vor …", yearsAgo: (n) => (n === 1 ? "vor 1 Jahr" : `vor ${n} Jahren`), noOtd: "An diesem Datum gibt es in früheren Jahren keine Besuche.", morning: "Morgens", afternoon: "Mittags", evening: "Abends", night: "Nachts", empty: "Keine Daten für dieses Jahr.", co2: "CO₂-Schätzung", co2Note: "geschätzt aus der Zeit pro Verkehrsmittel", co2NoteF: "Flüge mit echter Strecke, der Rest geschätzt", tod: "Tageszeit", flights: "Flüge", flightN: (n) => (n === 1 ? "1 Flug" : `${n} Flüge`), kg: "kg", t: "t", modes: { driving: "Auto", cycling: "Rad", walking: "Zu Fuß", running: "Laufen", flying: "Flug", train: "Bahn", bus: "Bus", unknown: "Sonstiges" } },
};
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

const CSS = `
:host{--dc-accent:var(--primary-color,#0a84ff);--dc-text:var(--primary-text-color,#0f172a);--dc-sub:var(--secondary-text-color,#64748b);--dc-line:var(--divider-color,rgba(15,23,42,.08));--dc-soft:color-mix(in srgb,var(--dc-text) 6%,transparent)}
ha-card{padding:16px 0 8px;overflow:hidden}
.hd{display:flex;align-items:baseline;justify-content:space-between;gap:12px;padding:0 16px}
.hd h2{margin:0;font-size:18px;font-weight:700;letter-spacing:-.01em;color:var(--dc-text)}
.hd span{font-size:12.5px;color:var(--dc-sub)}
.yp{display:flex;gap:6px;overflow-x:auto;padding:12px 16px 4px;scrollbar-width:none}
.yp::-webkit-scrollbar{display:none}
.yp button{font:inherit;border:0;cursor:pointer;flex:0 0 auto;padding:6px 12px;border-radius:99px;background:var(--dc-soft);color:var(--dc-text);font-size:13px;font-weight:600}
.yp button.on{background:var(--dc-accent);color:#fff}
.sec{padding:14px 16px 6px;border-top:1px solid var(--dc-line);margin-top:10px}
.sec:first-of-type{border-top:0}
.st{font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:.05em;color:var(--dc-sub);margin-bottom:10px;display:flex;justify-content:space-between;gap:8px}
.st em{font-style:normal;text-transform:none;letter-spacing:0;font-weight:500}
.em{padding:12px 16px;font-size:13px;color:var(--dc-sub)}
.sg{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;padding:2px 4px}
.stp{aspect-ratio:1;border-radius:50%;border:2px dashed var(--c);color:var(--c);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1px;padding:12%;transform:rotate(var(--r));background:color-mix(in srgb,var(--c) 7%,transparent);max-width:96px;width:100%;margin:auto;box-sizing:border-box}
.stp ha-icon{--mdc-icon-size:15px}
.stp b{font-size:clamp(11px,3vw,16px);font-weight:800;white-space:nowrap;letter-spacing:-.02em}
.stp span{font-size:8.5px;font-weight:600;color:var(--dc-sub);text-align:center;line-height:1.1}
.an .stp,.an .ps>div{animation:sp .5s cubic-bezier(.2,1.4,.4,1) both}
@keyframes sp{from{transform:rotate(var(--r)) scale(1.4);opacity:0}to{transform:rotate(var(--r)) scale(1);opacity:1}}
.yo{font-size:12.5px;color:var(--dc-sub);margin-top:10px}
.mb{display:flex;align-items:flex-end;gap:4px;height:120px}
.mi{flex:1;min-width:0;height:100%;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;gap:3px}
.mi i{width:100%;max-width:22px;border-radius:5px 5px 2px 2px;background:color-mix(in srgb,var(--dc-accent) 35%,transparent);display:block;max-height:calc(100% - 30px)}
.mi.top i{background:var(--dc-accent)}
.mi em{font-style:normal;font-size:9.5px;color:var(--dc-sub);height:11px;white-space:nowrap}
.mi b{font-size:10px;font-weight:600;color:var(--dc-sub)}
.hm{overflow-x:auto;scrollbar-width:none}
.hm::-webkit-scrollbar{display:none}
.hl,.hg{display:grid;grid-template-columns:repeat(var(--w),minmax(4px,1fr));gap:2px;min-width:300px}
.hl{font-size:9.5px;color:var(--dc-sub);margin-bottom:3px}
.hg{grid-auto-flow:column;grid-template-rows:repeat(7,auto)}
.hg i{display:block;aspect-ratio:1;border-radius:2px;background:var(--dc-soft)}
.hg i.x{background:none}.hg i.f{opacity:.35}
.l1{background:color-mix(in srgb,var(--dc-accent) 25%,transparent) !important}.l2{background:color-mix(in srgb,var(--dc-accent) 50%,transparent) !important}.l3{background:color-mix(in srgb,var(--dc-accent) 75%,transparent) !important}.l4{background:var(--dc-accent) !important}
.hf{display:flex;justify-content:flex-end;align-items:center;gap:3px;font-size:11px;color:var(--dc-sub);margin-top:6px}
.hf i{width:9px;height:9px;border-radius:2px;display:block;background:var(--dc-soft)}
.ps{display:grid;grid-template-columns:repeat(auto-fill,minmax(88px,1fr));gap:10px}
.ps>div{position:relative;aspect-ratio:1;border-radius:20px;border:2px dashed var(--c);background:color-mix(in srgb,var(--c) 6%,transparent);transform:rotate(var(--r));display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;padding:6px;text-align:center}
.ps .f{font-size:26px;line-height:1.1}
.ps b{font-size:11.5px;font-weight:700;color:var(--dc-text);max-width:100%;overflow:hidden;line-height:1.15;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;word-break:break-word}
.ps span{font-size:11px;font-weight:600;color:var(--c)}
.ps em{position:absolute;top:-8px;right:-6px;font-style:normal;font-size:10px;font-weight:700;color:#fff;background:#e20074;padding:2px 7px;border-radius:99px;transform:rotate(8deg)}
.pb{display:flex;height:8px;border-radius:99px;overflow:hidden;gap:2px;margin-top:12px}
.pb i{display:block;min-width:3px}
.ch{display:flex;flex-wrap:wrap;gap:6px;margin-top:12px}
.ch span{font-size:12.5px;font-weight:600;padding:5px 10px;border-radius:99px;background:color-mix(in srgb,var(--dc-accent) 12%,transparent);color:var(--dc-text)}
.ch .lb{background:none;padding:5px 0;color:var(--dc-sub);font-weight:600}
.sb{display:flex;height:12px;border-radius:99px;overflow:hidden;gap:2px}
.sb i{display:block;min-width:3px}
.sl{display:flex;flex-wrap:wrap;gap:6px 14px;margin-top:10px;font-size:12.5px;color:var(--dc-sub)}
.sl span{display:inline-flex;align-items:center;gap:5px}.sl b{color:var(--dc-text)}
.co{display:flex;align-items:baseline;gap:6px;margin:2px 0 10px;font-size:13px;color:var(--dc-sub)}.co b{font-size:26px;font-weight:750;color:var(--dc-text);letter-spacing:-.02em}.co span{margin-left:auto;font-size:11.5px}
.sl ha-icon{--mdc-icon-size:16px}
.sec .st+.sb{margin-top:0}
.st.sub{margin-top:18px}
.cr>span{display:flex;align-items:center;gap:6px}.cr>span ha-icon{--mdc-icon-size:16px;flex:none}
.fs{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px}.fs span{font-size:12.5px;font-weight:600;padding:5px 10px;border-radius:99px;background:color-mix(in srgb,#8b5cf6 12%,transparent);color:var(--dc-text)}
.fl{display:grid;grid-template-columns:52px minmax(0,1fr) auto;gap:2px 12px;align-items:baseline;padding:8px 0;border-top:1px solid var(--dc-line)}.fs+.fl{border-top:0}
.fl>span{font-size:12px;font-weight:700;color:#8b5cf6;white-space:nowrap}.fl b{font-size:14.5px;color:var(--dc-text);display:flex;align-items:center;gap:6px;white-space:nowrap;overflow:hidden;min-width:0}.fl b>span{overflow:hidden;text-overflow:ellipsis}.fl b ha-icon{--mdc-icon-size:15px;color:#8b5cf6}.fl em{font-style:normal;font-size:12px;color:var(--dc-sub);white-space:nowrap}.fl i{grid-column:2/4;font-style:normal;font-size:12px;color:var(--dc-sub);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.td{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;height:96px;align-items:end;margin-top:14px}
.td div{display:flex;flex-direction:column;align-items:center;justify-content:flex-end;gap:3px;height:100%}
.td i{width:100%;max-width:40px;border-radius:7px 7px 3px 3px;background:linear-gradient(180deg,#8b5cf6,var(--dc-accent));display:block;max-height:calc(100% - 32px);min-height:4px}
.td b{font-size:12px}.td span{font-size:11px;color:var(--dc-sub)}
.cr{display:grid;grid-template-columns:minmax(0,9em) minmax(0,1fr) auto;gap:10px;align-items:center;padding:4px 0;font-size:13px}
.cr>span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:600;color:var(--dc-text)}
.cr div{height:8px;border-radius:99px;background:var(--dc-soft);overflow:hidden}.cr div i{display:block;height:100%;border-radius:99px}
.cr b{font-size:12px;color:var(--dc-sub);font-weight:600}
.rg{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:8px}
.rc{border-radius:16px;padding:12px;background:var(--dc-soft);display:flex;flex-direction:column;gap:2px}
.rc ha-icon{--mdc-icon-size:18px;color:var(--c,var(--dc-accent))}
.rc span{font-size:11.5px;color:var(--dc-sub)}
.rc b{font-size:17px;font-weight:800;color:var(--dc-text)}
.rc em{font-style:normal;font-size:12px;color:var(--dc-sub)}
.ot{display:flex;flex-direction:column}
.ot div{display:grid;grid-template-columns:auto minmax(0,1fr);gap:4px 12px;padding:8px 0;border-top:1px solid var(--dc-line);align-items:baseline}
.ot div:first-child{border-top:0}
.ot span{font-size:12px;font-weight:700;color:var(--dc-accent);white-space:nowrap}
.ot b{font-size:14.5px;color:var(--dc-text);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ot em{grid-column:2;font-style:normal;font-size:12px;color:var(--dc-sub)}
@media (max-width:420px){.sg{gap:8px}}
@media (prefers-reduced-motion:reduce){*{animation:none !important}}
`;

class DawarichYearCard extends HTMLElement {
  setConfig(config) {
    this._config = { show_year_picker: true, sections: ALL, ...config };
    this._year = Number(config.year) || new Date().getFullYear();
    this._cache = this._cache || {};
    this._animated = false;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this._render();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this._load();
  }

  getCardSize() {
    return 12;
  }

  static getStubConfig() {
    return { sections: ["summary", "months", "heatmap", "passport"] };
  }

  get _lang() {
    return (this._hass?.locale?.language || this._hass?.language || "en").startsWith("de") ? "de" : "en";
  }

  get _t() {
    return T[this._lang];
  }

  _fmt(v, d = 0) {
    if (v == null || Number.isNaN(Number(v))) return "–";
    return Number(v).toLocaleString(this._hass?.locale?.language || this._lang, { maximumFractionDigits: d, minimumFractionDigits: 0 });
  }

  async _load(force) {
    const y = this._year;
    const c = this._cache[y];
    if (!force && c && (c.busy || Date.now() - c.t < 36e5)) return;
    this._cache[y] = { ...(c || {}), busy: true, t: Date.now() };
    this._render();
    try {
      const service_data = { year: y };
      if (this._config.config_entry_id) service_data.config_entry_id = this._config.config_entry_id;
      const res = await this._hass.callWS({ type: "call_service", domain: DOMAIN, service: "get_year", service_data, return_response: true });
      this._cache[y] = { data: res.response || res, t: Date.now(), busy: false };
    } catch (err) {
      this._cache[y] = { error: String(err?.message || err), t: Date.now(), busy: false };
    }
    this._render();
  }

  _monthNames(style) {
    return Array.from({ length: 12 }, (_, i) => new Date(2026, i, 1).toLocaleDateString(this._lang, { month: style }).replace(".", ""));
  }

  _render() {
    if (!this.shadowRoot || !this._config) return;
    const t = this._t;
    const c = this._cache[this._year] || {};
    const d = c.data;
    const sec = new Set(this._config.sections || ALL);
    let h = `<style>${CSS}</style><ha-card class="${this._animated ? "" : "an"}">`;
    if (this._config.header !== false) h += `<div class="hd"><h2>${esc(this._config.title || t.title)}</h2><span>${this._year}</span></div>`;
    const years = (d?.years || this._lastYears || []).filter((y) => y.km > 0);
    if (d?.years) this._lastYears = d.years;
    if (this._config.show_year_picker && years.length > 1) {
      h += `<div class="yp">${years.map((y) => `<button data-y="${y.year}" class="${y.year === this._year ? "on" : ""}">${y.year}</button>`).join("")}</div>`;
    }
    if (!d) {
      h += `<div class="em">${c.error ? esc(t.error) + ": " + esc(c.error) : t.loading}</div></ha-card>`;
      this.shadowRoot.innerHTML = h;
      this._bind();
      return;
    }
    if (!d.km && !Object.keys(d.days || {}).length) {
      h += `<div class="em">${t.empty}</div></ha-card>`;
      this.shadowRoot.innerHTML = h;
      this._bind();
      return;
    }
    const MN = this._monthNames("short");
    if (sec.has("summary")) {
      const st = [[t.km, this._fmt(d.km), "mdi:map-marker-path", "#34a866", -3], [t.countries, this._fmt(d.countries), "mdi:earth", "#0a84ff", 2], [t.cities, this._fmt(d.cities), "mdi:city-variant-outline", "#8b5cf6", -2], [t.active, this._fmt(d.active_days), "mdi:calendar-check", "#f59e0b", 3]];
      const pct = d.km ? (d.km / 40075) * 100 : null;
      const yoy = d.year_over_year?.distanceChangePercent;
      h += `<div class="sec"><div class="sg">${st.map((s) => `<div class="stp" style="--c:${s[3]};--r:${s[4]}deg"><ha-icon icon="${s[2]}"></ha-icon><b>${s[1]}</b><span>${s[0]}</span></div>`).join("")}</div>`;
      if (pct != null || yoy != null) h += `<div class="yo">${pct != null ? this._fmt(pct, 1) + " % " + t.earth : ""}${yoy != null ? " · " + (yoy > 0 ? "+" : "") + this._fmt(yoy) + " % " + t.yoy : ""}</div>`;
      h += `</div>`;
    }
    if (sec.has("months") && (d.monthly_km || []).some((v) => v > 0)) {
      const mv = d.monthly_km;
      const mx = Math.max(1, ...mv);
      const top = mv.indexOf(Math.max(...mv));
      h += `<div class="sec"><div class="st">${t.months}</div><div class="mb">${mv.map((v, i) => `<div class="mi${i === top ? " top" : ""}"><em>${v ? (v >= 1000 ? this._fmt(v / 1000, 1) + "k" : this._fmt(v)) : ""}</em><i style="height:${Math.max(3, (v / mx) * 100)}%"></i><b>${esc(MN[i].slice(0, 3))}</b></div>`).join("")}</div></div>`;
    }
    if (sec.has("heatmap") && Object.keys(d.days || {}).length) {
      const Y = this._year;
      const j1 = new Date(Y, 0, 1);
      const off = (j1.getDay() + 6) % 7;
      const n = Math.round((new Date(Y, 11, 31) - j1) / 864e5) + 1;
      const vals = Object.values(d.days).filter((v) => v > 0).sort((a, b) => a - b);
      const q = (p) => (vals.length ? vals[Math.min(vals.length - 1, Math.floor(p * vals.length))] : 0);
      const [q1, q2, q3] = [q(0.25), q(0.5), q(0.8)];
      let cells = "<i class='x'></i>".repeat(off);
      for (let i = 0; i < n; i++) {
        const dt = new Date(Y, 0, 1 + i);
        const k = `${Y}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
        const v = d.days[k];
        const lv = v == null ? "f" : v <= 0 ? "0" : v <= q1 ? "l1" : v <= q2 ? "l2" : v <= q3 ? "l3" : "l4";
        cells += `<i class="${lv}" title="${dt.toLocaleDateString(this._lang)}: ${v == null ? "–" : this._fmt(v, 1) + " km"}"></i>`;
      }
      const w = Math.ceil((off + n) / 7);
      let ml = "";
      for (let m = 0; m < 12; m++) ml += `<span style="grid-column:${Math.floor((off + Math.round((new Date(Y, m, 1) - j1) / 864e5)) / 7) + 1}">${esc(MN[m].slice(0, 3))}</span>`;
      h += `<div class="sec"><div class="st">${t.heatmap}</div><div class="hm" style="--w:${w}"><div class="hl">${ml}</div><div class="hg">${cells}</div></div><div class="hf">${t.less}<i></i><i class="l1"></i><i class="l2"></i><i class="l3"></i><i class="l4"></i>${t.more}</div></div>`;
    }
    if (sec.has("passport") && (d.country_days || []).length) {
      const P = d.country_days;
      const total = P.reduce((s, x) => s + x.days, 0) || 1;
      const fresh = new Set((d.first_time?.countries || []).map((x) => x.code));
      const rot = [-6, 4, -3, 5, -4, 3, -5, 2, -2];
      h += `<div class="sec"><div class="st">${t.passport}<em>${P.length} ${t.countries}</em></div><div class="ps">${P.map((x, i) => `<div style="--c:${PAL[i % PAL.length]};--r:${rot[i % 9]}deg"><span class="f">${x.flag || "🏳️"}</span><b>${esc(x.country)}</b><span>${this._fmt(x.days)} ${x.days === 1 ? t.day : t.days}</span>${fresh.has(x.code) ? `<em>${t.new}</em>` : ""}</div>`).join("")}</div><div class="pb">${P.map((x, i) => `<i style="flex:${x.days};background:${PAL[i % PAL.length]}" title="${esc(x.country)}: ${this._fmt((x.days / total) * 100)} %"></i>`).join("")}</div>`;
      const nc = d.first_time?.cities || [];
      if (nc.length) h += `<div class="ch"><span class="lb">${t.firstTime}</span>${nc.slice(0, 12).map((x) => `<span>${esc(x)}</span>`).join("")}${nc.length > 12 ? `<span>+${nc.length - 12}</span>` : ""}</div>`;
      h += `</div>`;
    }
    if (sec.has("travel")) {
      const M = Object.entries(d.travel_modes || {}).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]);
      const tod = d.time_of_day || {};
      const cities = d.top_cities || [];
      const TD = ["morning", "afternoon", "evening", "night"];
      const row = (k, frac, val) => `<div class="cr"><span><ha-icon icon="${(MODES[k] || MODES.unknown)[0]}" style="color:${(MODES[k] || MODES.unknown)[1]}"></ha-icon>${esc(t.modes[k] || k)}</span><div><i style="width:${Math.max(2, frac * 100)}%;background:${(MODES[k] || MODES.unknown)[1]}"></i></div><b>${val}</b></div>`;
      if (M.length || cities.length || (d.co2 && d.co2.total_kg > 0)) {
        h += `<div class="sec"><div class="st">${t.travel}</div>`;
        let first = true;
        if (M.length) first = false;
        const sub = (x) => { const r = `<div class="st${first ? "" : " sub"}">${x}</div>`; first = false; return r; };
        if (M.length) {
          const mx = M[0][1];
          h += M.map(([k, v]) => row(k, v / mx, `${this._fmt(v / 3600)} ${t.hours}`)).join("");
        }
        if (TD.some((k) => tod[k])) {
          const tm = Math.max(1, ...TD.map((k) => Number(tod[k]) || 0));
          h += sub(t.tod) + `<div class="td" style="margin-top:0;height:80px">${TD.map((k) => `<div><i style="height:${((Number(tod[k]) || 0) / tm) * 100}%"></i><b>${this._fmt(tod[k] || 0)} %</b><span>${t[k]}</span></div>`).join("")}</div>`;
        }
        const co2 = d.co2;
        if (co2 && co2.total_kg > 0) {
          const CM = Object.entries(co2.by_mode || {}).filter(([, v]) => v.kg > 0).sort((a, b) => b[1].kg - a[1].kg);
          const big = co2.total_kg >= 1000;
          const kgf = (kg) => (kg >= 1000 ? `${this._fmt(kg / 1000, 1)} ${t.t}` : `${this._fmt(kg)} ${t.kg}`);
          h += sub(t.co2) + `<div class="co"><b>${big ? this._fmt(co2.total_kg / 1000, 1) : this._fmt(co2.total_kg)}</b> ${big ? t.t : t.kg}<span>${co2.by_mode?.flying?.flights ? t.co2NoteF : t.co2Note}</span></div>`;
          if (CM.length) h += CM.map(([k, v]) => row(k, v.kg / CM[0][1].kg, kgf(v.kg))).join("");
        }
        if (cities.length) {
          const cm = Math.max(1, ...cities.map((x) => x.minutes || 0));
          h += sub(t.topPlaces) + cities.slice(0, 6).map((x, i) => `<div class="cr"><span>${esc(x.name)}</span><div><i style="width:${Math.max(2, ((x.minutes || 0) / cm) * 100)}%;background:${PAL[i % PAL.length]}"></i></div><b>${x.minutes >= 1440 ? this._fmt(x.minutes / 1440) + " " + t.days : this._fmt(x.minutes / 60) + " " + t.hours}</b></div>`).join("");
        }
        h += `</div>`;
      }
    }
    if (sec.has("flights") && (d.flights || []).length) {
      const F = [...d.flights].sort((a, b) => String(b.date).localeCompare(String(a.date)));
      const km = F.reduce((x, f) => x + (Number(f.km) || 0), 0);
      const kg = d.co2?.by_mode?.flying?.kg;
      h += `<div class="sec"><div class="st">${t.flights}<em>${t.flightN(F.length)}</em></div><div class="fs"><span>✈️ ${this._fmt(km)} km</span>${kg ? `<span>${kg >= 1000 ? this._fmt(kg / 1000, 1) + " " + t.t : this._fmt(kg) + " " + t.kg} CO₂</span>` : ""}<span>${this._fmt((km / 40075) * 100, 1)} % ${t.earth}</span></div>`;
      h += F.slice(0, 8).map((f) => `<div class="fl"><span>${esc(new Date(f.date + "T12:00:00").toLocaleDateString(this._lang, { day: "numeric", month: "short" }))}</span><b><span>${esc(f.from_name || f.from || "?")}</span><ha-icon icon="mdi:airplane"></ha-icon><span>${esc(f.to_name || f.to || "?")}</span></b><em>${f.km ? this._fmt(f.km) + " km" : ""}</em><i>${esc([f.from_name || f.to_name ? [f.from, f.to].filter(Boolean).join(" – ") : "", f.number, f.airline].filter(Boolean).join(" · "))}</i></div>`).join("");
      if (F.length > 8) h += `<div class="em" style="padding:4px 0">+${F.length - 8}</div>`;
      h += `</div>`;
    }
    if (sec.has("records")) {
      const r = d.records || {};
      const a = d.records_all_time || {};
      const MF = this._monthNames("long");
      const tiles = [];
      if (r.farthest_day) tiles.push(["mdi:rocket-launch-outline", "#ef4444", t.farthest, this._fmt(r.farthest_day.km) + " km", new Date(r.farthest_day.date).toLocaleDateString(this._lang, { day: "numeric", month: "long" })]);
      if (r.busiest_month) tiles.push(["mdi:calendar-month", "#0a84ff", t.busiest, this._fmt(r.busiest_month.km) + " km", MF[r.busiest_month.month - 1]]);
      if (r.longest_streak) tiles.push(["mdi:fire", "#f59e0b", t.streak, this._fmt(r.longest_streak) + " " + t.days, String(this._year)]);
      if (a.most_km) tiles.push(["mdi:trophy-outline", "#34a866", t.bestYear, this._fmt(a.most_km.km) + " km", `${a.most_km.year} · ${t.allTime}`]);
      if (a.most_countries) tiles.push(["mdi:earth", "#8b5cf6", t.mostCountries, this._fmt(a.most_countries.countries), `${a.most_countries.year} · ${t.allTime}`]);
      if (tiles.length) h += `<div class="sec"><div class="st">${t.records}</div><div class="rg">${tiles.map((x) => `<div class="rc" style="--c:${x[1]}"><ha-icon icon="${x[0]}"></ha-icon><span>${esc(x[2])}</span><b>${x[3]}</b><em>${esc(x[4])}</em></div>`).join("")}</div></div>`;
    }
    if (sec.has("on_this_day") && d.on_this_day) {
      const now = new Date();
      const date = now.toLocaleDateString(this._lang, { day: "numeric", month: "long" });
      h += `<div class="sec"><div class="st">${t.otd}<em>${esc(date)}</em></div>`;
      h += d.on_this_day.length
        ? `<div class="ot">${d.on_this_day.slice(0, 6).map((x) => `<div><span>${t.yearsAgo(now.getFullYear() - x.year)}</span><b>${esc(x.place)}</b>${x.places.length > 1 || x.city ? `<em>${esc([x.city, ...x.places.slice(1)].filter(Boolean).join(" · "))}</em>` : ""}</div>`).join("")}</div>`
        : `<div class="em" style="padding:0 0 8px">${t.noOtd}</div>`;
      h += `</div>`;
    }
    h += `</ha-card>`;
    this.shadowRoot.innerHTML = h;
    if (!this._animated) {
      this._animated = true;
      setTimeout(() => this.shadowRoot.querySelector("ha-card")?.classList.remove("an"), 1500);
    }
    this._bind();
  }

  _bind() {
    this.shadowRoot.querySelectorAll(".yp button").forEach((b) =>
      b.addEventListener("click", () => {
        this._year = Number(b.dataset.y);
        this._animated = false;
        this._render();
        this._load();
      })
    );
  }
}

if (!customElements.get("dawarich-year-card")) {
  customElements.define("dawarich-year-card", DawarichYearCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "dawarich-year-card",
    name: "Dawarich Year in Review",
    description: "Year review from Companion for Dawarich: stats, months, heatmap, passport, travel modes, flights, records and on this day",
    preview: false,
  });
}
})();
