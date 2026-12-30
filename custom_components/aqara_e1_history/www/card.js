/* aqara-e1-history-card: recordings of an Aqara Camera E1 (SD card or disk) on a 24 h timeline.
 * type: custom:aqara-e1-history-card
 * camera: Front door    # optional, name or id of one camera; without it a selector is shown
 * title: History        # optional
 * collapsed: true       # optional, start folded */
const API = "aqara_e1_history";
const TEXT = {
  en: { title: "History", loading: "Loading…", none: "No recordings on this day", no_card: "No SD card in the camera", card_error: "The SD card cannot be read", offline: "The camera is not reachable", no_disk: "The recording disk is not available", stopped: "Not recording right now", busy: "The camera is busy, try again", error: "Could not load the recordings", nocam: "No camera available", play: "This recording cannot be played", gap: "No recording here", prevDay: "Previous day", nextDay: "Next day", prevM: "Previous motion", nextM: "Next motion", motion: "Motion", rec: "Recording", refresh: "Refresh", free: "free" },
  tr: { title: "Geçmiş", loading: "Yükleniyor…", none: "Bu günde kayıt yok", no_card: "Kamerada hafıza kartı yok", card_error: "Hafıza kartı okunamıyor", offline: "Kameraya ulaşılamıyor", no_disk: "Kayıt diskine ulaşılamıyor", stopped: "Şu an kayıt yapılmıyor", busy: "Kamera meşgul, yeniden dene", error: "Kayıtlar alınamadı", nocam: "Gösterilecek kamera yok", play: "Bu kayıt oynatılamadı", gap: "Burada kayıt yok", prevDay: "Önceki gün", nextDay: "Sonraki gün", prevM: "Önceki hareket", nextM: "Sonraki hareket", motion: "Hareket", rec: "Kayıt", refresh: "Yenile", free: "boş" },
};
const HOUR = 3600;
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

class AqaraE1HistoryCard extends HTMLElement {
  setConfig(config) {
    this._config = config || {};
    this._open = !this._config.collapsed;
    this._built = false;
    if (this._hass) this._build();
  }
  set hass(hass) {
    this._hass = hass;
    if (!this._built && this._config) this._build();
  }
  getCardSize() { return this._open ? 7 : 1; }
  getGridOptions() { return { columns: 12, min_columns: 6 }; }
  static getStubConfig() { return {}; }
  disconnectedCallback() { this._stop(); }

  t(key) { return (TEXT[(this._hass.language || "en").slice(0, 2)] || TEXT.en)[key] || key; }
  $(id) { return this.shadowRoot.getElementById(id); }

  _build() {
    this._built = true;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this.shadowRoot.innerHTML = `
      <style>
        :host { --rec: rgba(3,155,229,.28); --mot: #0288d1; }
        ha-card { overflow: hidden; }
        [hidden] { display: none !important; }
        #head { display: flex; align-items: center; gap: 12px; width: 100%; padding: 10px 12px; border: 0; background: none; color: var(--primary-text-color); font: inherit; font-weight: 500; text-align: left; cursor: pointer; }
        #head ha-icon { color: var(--state-icon-color, var(--secondary-text-color)); }
        #head span { flex: 1; }
        #body { padding: 0 12px 12px; }
        .row { display: flex; align-items: center; gap: 4px; margin: 6px 0; }
        .row .grow { flex: 1; text-align: center; font-variant-numeric: tabular-nums; }
        button.i { border: 0; background: none; color: var(--primary-text-color); padding: 8px; border-radius: 50%; cursor: pointer; line-height: 0; }
        button.i:hover { background: var(--secondary-background-color); }
        button.i:disabled { opacity: .3; cursor: default; }
        button:focus-visible, .bar:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 1px; }
        input, select { font: inherit; color: var(--primary-text-color); background: var(--secondary-background-color); border: 0; border-radius: 8px; padding: 6px 8px; min-width: 0; }
        select { width: 100%; }
        #stage { position: relative; background: #000; border-radius: 8px; overflow: hidden; aspect-ratio: 16/9; }
        video { width: 100%; height: 100%; display: block; }
        #msg { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; text-align: center; padding: 16px; color: #fff; pointer-events: none; }
        .bar { position: relative; height: 26px; border-radius: 6px; background: var(--secondary-background-color); overflow: hidden; cursor: pointer; touch-action: none; }
        #zoom { height: 40px; }
        .bar canvas { position: absolute; inset: 0; width: 100%; height: 100%; }
        .ticks { display: flex; justify-content: space-between; font-size: 11px; color: var(--secondary-text-color); margin: 2px 0 8px; font-variant-numeric: tabular-nums; }
        .legend { display: flex; gap: 14px; font-size: 12px; color: var(--secondary-text-color); flex-wrap: wrap; }
        .legend i { display: inline-block; width: 12px; height: 12px; border-radius: 3px; vertical-align: -2px; margin-right: 5px; }
      </style>
      <ha-card>
        <button id="head" aria-expanded="false"><ha-icon icon="mdi:history"></ha-icon><span></span><ha-icon id="chev"></ha-icon></button>
        <div id="body" hidden>
          <div class="row" id="camrow" hidden><select id="cam"></select></div>
          <div class="row">
            <button class="i" id="pd"><ha-icon icon="mdi:chevron-left"></ha-icon></button>
            <div class="grow"><input type="date" id="date"></div>
            <button class="i" id="nd"><ha-icon icon="mdi:chevron-right"></ha-icon></button>
            <button class="i" id="re"><ha-icon icon="mdi:refresh"></ha-icon></button>
          </div>
          <div id="stage"><video id="v" controls playsinline muted preload="auto"></video><div id="msg"></div></div>
          <div class="row">
            <button class="i" id="pm"><ha-icon icon="mdi:skip-previous"></ha-icon></button>
            <div class="grow" id="now"></div>
            <button class="i" id="nm"><ha-icon icon="mdi:skip-next"></ha-icon></button>
          </div>
          <div class="bar" id="zoom"><canvas></canvas></div>
          <div class="ticks" id="zt"></div>
          <div class="bar" id="day"><canvas></canvas></div>
          <div class="ticks" id="dt"></div>
          <div class="legend"><span><i style="background:var(--mot)"></i><b id="lm" style="font-weight:400"></b></span><span><i style="background:var(--rec)"></i><b id="lr" style="font-weight:400"></b></span><span id="space"></span></div>
        </div>
      </ha-card>`;
    this.$("head").querySelector("span").textContent = this._config.title || this.t("title");
    this.$("lm").textContent = this.t("motion");
    this.$("lr").textContent = this.t("rec");
    for (const [id, key] of [["pd", "prevDay"], ["nd", "nextDay"], ["re", "refresh"], ["pm", "prevM"], ["nm", "nextM"]]) {
      this.$(id).title = this.t(key);
      this.$(id).setAttribute("aria-label", this.t(key));
    }
    this.$("head").onclick = () => { this._open = !this._open; this._toggle(); };
    this.$("cam").onchange = (e) => { this._cam = e.target.value; this._load(); };
    this.$("date").onchange = (e) => { if (e.target.value) this._load(e.target.value); };
    this.$("pd").onclick = () => this._shift(-1);
    this.$("nd").onclick = () => this._shift(1);
    this.$("re").onclick = () => this._load(this._date, true);
    this.$("pm").onclick = () => this._motion(-1);
    this.$("nm").onclick = () => this._motion(1);
    this._bar("day", () => [this._data.begin, this._data.end]);
    this._bar("zoom", () => this._window());
    const v = this.$("v");
    this._skips = 0;
    v.muted = true;                       // always start silent
    v.ontimeupdate = () => { if (this._clip && !v.seeking) { this._pos = this._clip.start + v.currentTime; this._draw(); } };
    v.onended = () => this._next();
    v.onerror = () => {                   // a clip cut off by a power loss: say so and go on with the next one
      if (!this._clip || !v.getAttribute("src")) return;
      this._say(this.t("play"));
      const token = this._token;
      if (this._skips++ < 3) setTimeout(() => { if (token === this._token) this._next(); }, 1200);
    };
    v.onplaying = () => { this._skips = 0; this._say(""); };
    new ResizeObserver(() => this._draw()).observe(this.$("body"));
    this._toggle();
  }

  _toggle() {
    this.$("body").hidden = !this._open;
    this.$("head").setAttribute("aria-expanded", String(this._open));
    this.$("chev").setAttribute("icon", this._open ? "mdi:chevron-up" : "mdi:chevron-down");
    if (this._open) this._cameras(); else this._stop();
  }
  _stop() {
    const v = this.shadowRoot && this.$("v");
    if (v) { v.pause(); v.removeAttribute("src"); v.load(); }   // also ends the transfer from the camera
    this._clip = null;
    this._token = {};
  }
  _say(text) { this.$("msg").textContent = text; }

  async _cameras() {
    try {
      const list = await this._hass.callWS({ type: `${API}/cameras` });
      const want = this._config.camera;
      const cams = want ? list.filter((c) => c.name === want || c.id === want) : list;
      if (!cams.length) { this._empty(this.t("nocam")); return; }
      const sel = this.$("cam");
      sel.replaceChildren(...cams.map((c) => Object.assign(document.createElement("option"), { value: c.id, textContent: c.name })));
      if (!cams.some((c) => c.id === this._cam)) this._cam = cams[0].id;
      sel.value = this._cam;
      this.$("camrow").hidden = cams.length < 2;
      this._load();
    } catch (e) { this._empty(this.t("error")); }
  }
  _today() { return new Intl.DateTimeFormat("en-CA", { timeZone: this._hass.config.time_zone }).format(new Date()); }
  _shift(n) { const d = new Date(this._date + "T12:00:00Z"); d.setUTCDate(d.getUTCDate() + n); this._load(d.toISOString().slice(0, 10)); }
  _empty(text) { this._data = null; this._pos = null; this._say(text); this.$("now").textContent = ""; this.$("space").textContent = ""; this._draw(); }

  async _load(date = this._date || this._today(), keep = false) {
    const pos = keep ? this._pos : null;
    this._stop();
    const token = this._token;
    this._date = date;
    this.$("date").value = date;
    this.$("date").max = this._today();
    this.$("nd").disabled = date >= this._today();
    this._empty(this.t("loading"));
    try {
      const data = await this._hass.callWS({ type: `${API}/day`, camera: this._cam, date });
      if (token !== this._token) return;
      this._data = data;
      if (data.oldest) this.$("date").min = data.oldest;
      this.$("pd").disabled = !!data.oldest && date < data.oldest;
      const c = data.card || {};
      if (c.total_mb) this.$("space").textContent = `${Math.round(c.free_mb / 1024)} / ${Math.round(c.total_mb / 1024)} GB ${this.t("free")}` + (data.recording === false ? ` · ${this.t("stopped")}` : "");
      const last = data.clips[data.clips.length - 1];
      this._say(last ? "" : this.t("none"));
      this._pos = pos ?? (last ? last.start : null);
      if (last) this._seek(this._pos, false); else this._draw();
    } catch (e) {
      if (token === this._token) this._empty(this.t(["no_card", "card_error", "offline", "busy", "no_disk"].includes(e && e.code) ? e.code : "error"));
    }
  }

  /* index of the last clip that starts at or before ts */
  _at(ts) { let a = 0, b = this._data.clips.length; while (a < b) { const m = (a + b) >> 1; if (this._data.clips[m].start <= ts) a = m + 1; else b = m; } return a - 1; }

  async _seek(ts, play = true) {
    if (!this._data || !this._data.clips.length) return;
    const clips = this._data.clips;
    let i = this._at(ts);
    if (i < 0 || ts >= clips[i].start + clips[i].duration + 2) {      // in a gap: go on with the next clip
      if (i + 1 < clips.length) { i += 1; ts = clips[i].start; } else ts = clips[i].start;
    }
    const clip = clips[i], v = this.$("v"), offset = Math.max(0, ts - clip.start);
    this._pos = ts;
    this._draw();
    if (this._clip === clip && v.readyState > 0) { v.currentTime = offset; if (play) v.play().catch(() => {}); return; }
    this._clip = clip;
    const token = (this._token = {});
    v.pause();
    this._say(this.t("loading"));
    try {
      const { path } = await this._hass.callWS({ type: "auth/sign_path", path: `/api/${API}/${this._cam}/${clip.id}`, expires: 3600 });
      if (token !== this._token) return;
      v.src = path;
      v.onloadedmetadata = () => {
        if (token !== this._token) return;
        if (offset) v.currentTime = Math.min(offset, Math.max(0, v.duration - 0.5));
        this._say("");
        if (play) v.play().catch(() => {});
      };
    } catch (e) { if (token === this._token) this._say(this.t("error")); }
  }
  _next() {
    const i = this._data && this._clip ? this._data.clips.indexOf(this._clip) : -1;
    if (i >= 0 && i + 1 < this._data.clips.length) this._seek(this._data.clips[i + 1].start);
  }
  /* Motion events that belong together count as one. */
  _groups() {
    if (this._groupsOf !== this._data) {
      this._groupsOf = this._data;
      this._g = [];
      for (const [s, d] of (this._data ? this._data.motion : [])) {
        const l = this._g[this._g.length - 1];
        if (l && s <= l[1] + 15) l[1] = Math.max(l[1], s + d); else this._g.push([s, s + d]);
      }
    }
    return this._g;
  }
  _motion(dir) {
    if (!this._data || this._pos == null) return;
    const g = this._groups();
    const hit = dir > 0 ? g.find((x) => x[0] > this._pos + 3) : [...g].reverse().find((x) => x[0] < this._pos - 5);
    if (hit) this._seek(Math.max(this._data.begin, hit[0] - 2));
  }

  _window() {
    const d = this._data, mid = this._drag ?? this._pos ?? d.begin;
    const a = clamp(mid - HOUR / 2, d.begin, Math.max(d.begin, d.end - HOUR));
    return [a, a + HOUR];
  }
  _bar(id, range) {
    const el = this.$(id);
    let r = null;
    const ts = (e) => { const b = el.getBoundingClientRect(); return r[0] + clamp((e.clientX - b.left) / b.width, 0, 0.99999) * (r[1] - r[0]); };
    el.onpointerdown = (e) => { if (!this._data) return; r = range(); el.setPointerCapture(e.pointerId); this._mark = ts(e); if (id === "day") this._drag = this._mark; this._draw(); };
    el.onpointermove = (e) => { if (!r) return; this._mark = ts(e); if (id === "day") this._drag = this._mark; this._draw(); };
    el.onpointerup = (e) => { if (!r) return; const x = ts(e); r = null; this._mark = this._drag = null; this._seek(x); };
    el.onpointercancel = () => { r = null; this._mark = this._drag = null; this._draw(); };
  }
  _clock(ts, sec) {
    return new Intl.DateTimeFormat(this._hass.language, { hour: "2-digit", minute: "2-digit", ...(sec ? { second: "2-digit" } : {}), hourCycle: "h23", timeZone: this._hass.config.time_zone }).format(ts * 1000);
  }
  _paint(id, a, b) {
    const cv = this.$(id).firstElementChild, w = cv.clientWidth, h = cv.clientHeight, dpr = window.devicePixelRatio || 1;
    if (!w) return;
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) { cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); }
    const g = cv.getContext("2d"), css = getComputedStyle(this), x = (t) => ((t - a) / (b - a)) * w;
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, w, h);
    if (!this._data) return;
    const box = (s, e, min) => { if (e > a && s < b) { const p = x(Math.max(s, a)); g.fillRect(p, 0, Math.max(min, x(Math.min(e, b)) - p), h); } };
    g.fillStyle = css.getPropertyValue("--rec");
    let run = null;                        // joined, otherwise the edges of see-through boxes overlap
    for (const c of this._data.clips) { if (run && c.start <= run[1] + 2) run[1] = c.start + c.duration; else { if (run) box(run[0], run[1], 1); run = [c.start, c.start + c.duration]; } }
    if (run) box(run[0], run[1], 1);
    g.fillStyle = css.getPropertyValue("--mot");
    for (const [s, d] of this._data.motion) box(s, s + d, 1.5);
    const p = this._mark ?? this._pos;
    if (p != null && p >= a && p <= b) { g.fillStyle = css.getPropertyValue("--error-color") || "#db4437"; g.fillRect(clamp(x(p) - 1, 0, w - 2), 0, 2, h); }
  }
  _ticks(id, a, b, n) {
    const key = `${a}-${b}`, el = this.$(id);
    if (el.dataset.key === key) return;
    el.dataset.key = key;
    el.replaceChildren(...Array.from({ length: n + 1 }, (_, i) => Object.assign(document.createElement("span"), { textContent: i === n && b - a > 23 * HOUR ? "24:00" : this._clock(a + ((b - a) * i) / n) })));
  }
  _draw() {
    if (!this._open) return;
    const d = this._data;
    if (!d) { for (const id of ["day", "zoom"]) this._paint(id, 0, 1); for (const id of ["dt", "zt"]) { this.$(id).replaceChildren(); this.$(id).dataset.key = ""; } this.$("pm").disabled = this.$("nm").disabled = true; return; }
    const [a, b] = this._window();
    this._paint("day", d.begin, d.end); this._ticks("dt", d.begin, d.end, 4);
    this._paint("zoom", a, b); this._ticks("zt", a, b, 4);
    const p = this._mark ?? this._pos;
    this.$("now").textContent = p == null ? "" : this._clock(p, true);
    this.$("pm").disabled = this.$("nm").disabled = !d.motion.length;
  }
}
if (!customElements.get("aqara-e1-history-card")) {
  customElements.define("aqara-e1-history-card", AqaraE1HistoryCard);
  (window.customCards = window.customCards || []).push({ type: "aqara-e1-history-card", name: "Aqara E1 History", description: "SD card recordings with motion on a timeline" });
}
