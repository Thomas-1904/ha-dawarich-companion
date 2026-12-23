/* Companion for Dawarich – timeline card
 * type: custom:dawarich-timeline-card
 * options: title, config_entry_id, days (1-14, default 7), show_tracks (default true)
 */
const CARD_VERSION = "2026.12.12";
const DOMAIN = "dawarich_companion";

const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

class DawarichTimelineCard extends HTMLElement {
  setConfig(config) {
    this._config = { days: 7, show_tracks: true, ...config };
    this._day = 0;
    this._open = null;
    this._cache = {};
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this._render();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this._load();
  }

  getCardSize() {
    return 6;
  }

  static getStubConfig() {
    return { days: 7, show_tracks: true };
  }

  _lang() {
    return (this._hass?.locale?.language || this._hass?.language || "en").startsWith("de") ? "de" : "en";
  }

  _t(key) {
    const T = {
      de: { title: "Timeline", today: "Heute", empty: "Keine Besuche an diesem Tag.", loading: "Lade …", visits: "Besuche", km: "km", travel: "Unterwegs", confirm: "Bestätigen", decline: "Ablehnen", suggested: "Vorschlag", error: "Daten konnten nicht geladen werden" },
      en: { title: "Timeline", today: "Today", empty: "No visits on this day.", loading: "Loading …", visits: "Visits", km: "km", travel: "On the move", confirm: "Confirm", decline: "Decline", suggested: "Suggested", error: "Could not load data" },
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

  async _load(force = false) {
    if (!this._hass) return;
    const day = this._day;
    if (this._cache[day] && !force && day !== 0) return this._render();
    const start = this._dayStart(day);
    const end = new Date(start.getTime() + 86400000 - 1000);
    const fmt = (d) => d.toISOString();
    this._loading = true;
    this._render();
    try {
      // Dawarich filters visits by their start: look back for stays that began earlier (overnight)
      const v = await this._call("get_visits", { start: fmt(new Date(start.getTime() - 3 * 86400000)), end: fmt(end) });
      let tracks = [];
      if (this._config.show_tracks) {
        try {
          tracks = (await this._call("get_tracks", { start: fmt(start), end: fmt(end) })).tracks || [];
        } catch (e) {
          tracks = [];
        }
      }
      this._cache[day] = { visits: (v.visits || []).filter((x) => x.status !== "declined" && (!x.end || new Date(x.end) > start)), tracks, error: null };
    } catch (e) {
      this._cache[day] = { visits: [], tracks: [], error: e?.message || String(e) };
    }
    this._loading = false;
    if (day === this._day) this._render();
  }

  _hm(iso) {
    return iso ? new Date(iso).toLocaleTimeString(this._lang(), { hour: "2-digit", minute: "2-digit" }) : "";
  }

  _dur(min) {
    if (min == null) return "";
    const m = Math.round(min);
    if (m < 60) return `${m} min`;
    const h = Math.floor(m / 60);
    return `${h}:${String(m % 60).padStart(2, "0")} h`;
  }

  _km(d) {
    if (d == null) return null;
    return d / 1000; // Dawarich reports tracks in metres
  }

  _render() {
    if (!this.shadowRoot || !this._config) return;
    const lang = this._lang();
    const data = this._cache[this._day];
    const start = this._dayStart(this._day);
    let strip = "";
    for (let i = Math.min(this._config.days, 14) - 1; i >= 0; i--) {
      const d = this._dayStart(i);
      strip += `<button class="dy ${i === this._day ? "on" : ""}" data-d="${i}"><em>${i === 0 ? this._t("today") : d.toLocaleDateString(lang, { weekday: "short" })}</em><b>${d.getDate()}</b></button>`;
    }
    let body = "";
    if (!data || this._loading) body = `<div class="em">${this._t("loading")}</div>`;
    else if (data.error) body = `<div class="em">${this._t("error")}: ${esc(data.error)}</div>`;
    else if (!data.visits.length) body = `<div class="em">${this._t("empty")}</div>`;
    else {
      const vs = [...data.visits].sort((a, b) => new Date(a.start) - new Date(b.start));
      vs.forEach((v, i) => {
        if (i > 0) {
          const prevEnd = new Date(vs[i - 1].end || vs[i - 1].start);
          const thisStart = new Date(v.start);
          const gap = (thisStart - prevEnd) / 60000;
          if (gap > 2) {
            const tr = data.tracks.filter((t) => new Date(t.start) >= new Date(prevEnd.getTime() - 600000) && new Date(t.end) <= new Date(thisStart.getTime() + 600000));
            const km = tr.reduce((s, t) => s + (this._km(t.distance) || 0), 0);
            const emoji = tr.find((t) => t.mode_emoji)?.mode_emoji || "";
            body += `<div class="it mv"><span class="tm">${this._hm(prevEnd.toISOString())}</span><span class="mvx">${emoji ? esc(emoji) + " " : ""}${this._t("travel")} · ${this._dur(gap)}${km ? ` · ${km.toLocaleString(lang, { maximumFractionDigits: 1 })} km` : ""}</span></div>`;
          }
        }
        const open = this._open === v.id;
        const sub = [v.city, v.country].filter(Boolean).join(", ");
        body += `<div class="it st"><span class="tm">${this._hm(v.start)}</span><span class="dot ${v.status === "suggested" ? "sg" : ""}"></span>
          <div class="cd" data-v="${esc(v.id)}"><div class="ch"><b>${esc(v.short_name || v.name || "?")}</b><span class="du">${v.end ? this._dur(v.duration_min) : this._hm(v.start) + " –"}</span></div>
          ${sub || v.status === "suggested" ? `<div class="sb">${[esc(sub), v.status === "suggested" ? `<i>${this._t("suggested")}</i>` : ""].filter(Boolean).join(" · ")}</div>` : ""}
          ${open && v.status === "suggested" ? `<div class="ac"><button data-s="confirmed" data-id="${esc(v.id)}">${this._t("confirm")}</button><button data-s="declined" data-id="${esc(v.id)}">${this._t("decline")}</button></div>` : ""}
          ${open && v.name && v.name !== v.short_name ? `<div class="full">${esc(v.name)}</div>` : ""}</div></div>`;
      });
    }
    const km = data && !data.error ? data.tracks.reduce((s, t) => s + (this._km(t.distance) || 0), 0) : 0;
    const count = data && !data.error ? data.visits.length : 0;
    this.shadowRoot.innerHTML = `
      <style>
        :host { display:block; }
        ha-card { padding:16px; }
        .hd { display:flex; justify-content:space-between; align-items:flex-end; margin-bottom:12px; }
        .hd em { font-style:normal; font-size:12px; color:var(--secondary-text-color); }
        .hd h2 { margin:0; font-size:24px; font-weight:700; letter-spacing:-.02em; }
        .sm { display:flex; gap:14px; text-align:center; font-size:11px; color:var(--secondary-text-color); }
        .sm b { display:block; font-size:16px; color:var(--primary-text-color); }
        .strip { display:flex; gap:4px; margin-bottom:16px; }
        .dy { flex:1; border:none; background:none; cursor:pointer; padding:6px 0; border-radius:12px; color:var(--primary-text-color); font:inherit; }
        .dy em { display:block; font-style:normal; font-size:10px; color:var(--secondary-text-color); }
        .dy b { font-size:15px; }
        .dy.on { background:var(--primary-color); color:var(--text-primary-color, #fff); }
        .dy.on em { color:inherit; opacity:.8; }
        .tl { position:relative; padding-left:64px; }
        .it { position:relative; }
        .it::before { content:""; position:absolute; left:-16px; top:0; bottom:0; width:2px; background:var(--divider-color); }
        .it:first-child::before { top:18px; } .it:last-child::before { bottom:auto; height:18px; }
        .it:only-child::before { display:none; }
        .mv::before { background:none; border-left:2px dashed var(--divider-color); width:0; }
        .tm { position:absolute; left:-64px; width:40px; text-align:right; top:12px; font-size:12px; font-weight:600; color:var(--secondary-text-color); }
        .st { padding:4px 0; }
        .dot { position:absolute; left:-22px; top:14px; width:14px; height:14px; border-radius:50%; background:var(--primary-color); box-shadow:0 0 0 3px var(--card-background-color, #fff); }
        .dot.sg { background:var(--warning-color, #f59e0b); }
        .cd { background:var(--secondary-background-color); border-radius:14px; padding:10px 12px; cursor:pointer; }
        .ch { display:flex; justify-content:space-between; gap:8px; align-items:center; }
        .ch b { font-size:14px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
        .du { font-size:12px; color:var(--secondary-text-color); white-space:nowrap; }
        .sb, .full { font-size:12px; color:var(--secondary-text-color); margin-top:3px; }
        .mv { padding:8px 0; } .mv .tm { top:8px; font-weight:400; }
        .mvx { font-size:12px; color:var(--secondary-text-color); }
        .ac { display:flex; gap:8px; margin-top:8px; }
        .ac button { flex:1; border:none; border-radius:10px; padding:7px; cursor:pointer; font:inherit; font-size:12px; font-weight:600; background:var(--primary-color); color:var(--text-primary-color, #fff); }
        .ac button[data-s="declined"] { background:var(--divider-color); color:var(--primary-text-color); }
        .em { padding:20px 0; text-align:center; color:var(--secondary-text-color); font-size:13px; margin-left:-64px; }
      </style>
      <ha-card>
        <div class="hd"><div><em>${esc(this._config.title || start.toLocaleDateString(lang, { weekday: "long" }))}</em><h2>${start.toLocaleDateString(lang, { day: "numeric", month: "short" })}</h2></div>
          <div class="sm"><span><b>${count}</b>${this._t("visits")}</span>${km ? `<span><b>${km.toLocaleString(lang, { maximumFractionDigits: 0 })}</b>${this._t("km")}</span>` : ""}</div></div>
        <div class="strip">${strip}</div>
        <div class="tl">${body}</div>
      </ha-card>`;
    this.shadowRoot.querySelectorAll(".dy").forEach((b) =>
      b.addEventListener("click", () => {
        this._day = Number(b.dataset.d);
        this._open = null;
        this._load();
      })
    );
    this.shadowRoot.querySelectorAll(".cd").forEach((c) =>
      c.addEventListener("click", (ev) => {
        if (ev.target.closest("button")) return;
        const id = Number(c.dataset.v);
        this._open = this._open === id ? null : id;
        this._render();
      })
    );
    this.shadowRoot.querySelectorAll(".ac button").forEach((b) =>
      b.addEventListener("click", async () => {
        await this._hass.callService(DOMAIN, "set_visit_status", {
          visit_id: Number(b.dataset.id),
          status: b.dataset.s,
          ...(this._config.config_entry_id ? { config_entry_id: this._config.config_entry_id } : {}),
        });
        this._open = null;
        this._load(true);
      })
    );
  }
}

if (!customElements.get("dawarich-timeline-card")) {
  customElements.define("dawarich-timeline-card", DawarichTimelineCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "dawarich-timeline-card",
    name: "Dawarich Timeline",
    description: "Visits and routes of a day from Companion for Dawarich",
    preview: false,
  });
  console.info(`%c COMPANION FOR DAWARICH %c ${CARD_VERSION} `, "background:#0f766e;color:#fff;padding:2px 4px;border-radius:3px 0 0 3px", "background:#134e4a;color:#fff;padding:2px 4px;border-radius:0 3px 3px 0");
}
