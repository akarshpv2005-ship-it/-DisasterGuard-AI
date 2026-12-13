(() => {
  const COLORS = { earthquake:"#ff9b52", tsunami:"#55e6e2", cyclone:"#b789ff", flood:"#42a5ff",
                   wildfire:"#ff5d63", landslide:"#b88964", disaster:"#e879f9" };
  const LABELS = { earthquake:"Earthquake", tsunami:"Tsunami", cyclone:"Cyclone", flood:"Flood",
                   wildfire:"Forest fire", landslide:"Landslide", disaster:"Disaster alert" };
  const MAX_EVENT_AGE_MS = 5 * 24 * 60 * 60 * 1000;

  const st = document.createElement("style");
  st.textContent = `
  .hzt{min-width:0}
  .hzt-controls{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:6px}
  .hzt-live-label{display:flex;align-items:center;gap:7px;color:var(--accent-text);font:700 10px "JetBrains Mono",monospace;letter-spacing:.1em}
  .hzt-live-label i{width:7px;height:7px;border-radius:50%;background:#22c55e;animation:hztPulse 1.6s infinite}
  .hzt .hzt-all{border:1px solid var(--line-strong);border-radius:7px;padding:4px 8px;background:#203653;
    color:var(--accent-text);font:700 9px "JetBrains Mono",monospace;cursor:pointer;white-space:nowrap}
  .hzt .hzt-all:hover{background:#294b79}
  .hzt .hzt-all:disabled{opacity:.55;cursor:default}
  .hzt .hzt-item{display:flex;width:100%;min-width:0;gap:10px;align-items:flex-start;padding:9px 11px;border-radius:12px;cursor:pointer;
    background:var(--bg-elevated);border:1px solid rgba(148,163,184,.28);border-left:4px solid var(--c);color:inherit;text-align:left;
    animation:hztIn .55s cubic-bezier(.2,.8,.2,1) both}
  .hzt .hzt-item:hover{border-color:var(--c)}
  .hzt-dot{flex:none;width:10px;height:10px;margin-top:5px;border-radius:50%;background:var(--c);box-shadow:0 0 10px var(--c)}
  .hzt-body{min-width:0;flex:1}
  .hzt-top{display:flex;justify-content:space-between;gap:8px;font:700 10.5px "JetBrains Mono",monospace;letter-spacing:.12em;text-transform:uppercase}
  .hzt-type{color:var(--c)} .hzt-count{color:#94a3b8}
  .hzt-title{margin:4px 0 3px;color:#f1f5f9;font:600 13px/1.35 "DM Sans",sans-serif}
  .hzt-meta{color:#a9bccb;font:500 11px "DM Sans",sans-serif}
  .hzt-msg{color:#cbd5e1;font-size:12px;padding:8px 2px}
  .hzt-home{margin-bottom:16px;padding:12px}
  .hzt-dialog{width:min(720px,calc(100vw - 28px));max-width:none;max-height:min(82vh,760px);padding:0;overflow:hidden;
    border:1px solid var(--line-strong);border-radius:18px;background:var(--panel);color:#e2e8f0;box-shadow:0 24px 80px rgba(0,0,0,.65)}
  .hzt-dialog::backdrop{background:rgba(1,5,12,.72);backdrop-filter:blur(5px)}
  .hzt-dialog-head{position:sticky;top:0;z-index:1;display:flex;align-items:center;justify-content:space-between;gap:12px;
    padding:15px 18px;border-bottom:1px solid rgba(148,163,184,.2);background:var(--bg-elevated)}
  .hzt-dialog-title{color:var(--accent-text);font:700 12px "JetBrains Mono",monospace;letter-spacing:.12em}
  .hzt-dialog-close{border:1px solid rgba(148,163,184,.3);border-radius:8px;padding:5px 9px;background:transparent;color:#cbd5e1;cursor:pointer}
  .hzt-dialog-list{display:flex;max-height:calc(82vh - 60px);flex-direction:column;gap:7px;overflow:auto;padding:12px}
  .hzt-all-item{display:flex;align-items:center;gap:10px;border:1px solid rgba(148,163,184,.16);border-left:3px solid var(--c);
    border-radius:9px;padding:9px 11px;background:rgba(148,163,184,.04);color:inherit;text-align:left;cursor:pointer}
  .hzt-all-item:hover{border-color:var(--c);background:rgba(45,212,191,.06)}
  .hzt-all-item .hzt-body{display:flex;align-items:center;gap:10px}
  .hzt-all-item .hzt-type{flex:0 0 90px;font:700 9px "JetBrains Mono",monospace;text-transform:uppercase}
  .hzt-all-item .hzt-title{flex:1;margin:0;font-size:12px}
  .hzt-all-item .hzt-meta{flex:0 0 auto;font-size:10px}
  @media(max-width:540px){
    .hzt-all-item .hzt-body{display:grid;gap:4px}
  }
  @keyframes hztIn{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:none}}
  @keyframes hztPulse{50%{opacity:.3}}`;
  document.head.append(st);

  const ago = (t) => {
    const m = Math.round((Date.now() - new Date(t)) / 60000);
    if (!t || isNaN(m)) return "";
    if (m < 1) return "just now";
    if (m < 60) return m + " min ago";
    const h = Math.round(m / 60);
    return h < 24 ? h + " h ago" : Math.round(h / 24) + " d ago";
  };

  async function getQuakes() {
    try {
      const r = await fetch("https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson");
      const d = await r.json();
      return d.features.filter((f) => f.geometry && f.properties.mag != null)
        .map((f) => ({ type: "earthquake",
          title: `M${f.properties.mag.toFixed(1)} · ${f.properties.place || "Unknown location"}`,
          meta: ["USGS", ago(f.properties.time)],
          timestamp: f.properties.time,
          lat: f.geometry.coordinates[1], lng: f.geometry.coordinates[0] }));
    } catch { return []; }
  }

  async function getAlerts(url) {
    try {
      const r = await fetch(url);
      if (!r.ok) return [];
      const d = await r.json();
      return (d.alerts || []).map((a) => ({
        type: LABELS[a.type] ? a.type : "disaster",
        title: a.title || "GDACS alert",
        meta: ["GDACS", a.alert_level ? a.alert_level + " alert" : "", ago(a.published)],
        timestamp: Date.parse(a.published || ""),
        lat: a.latitude, lng: a.longitude }));
    } catch { return []; }
  }

  const el = (tag, cls, txt) => { const x = document.createElement(tag); if (cls) x.className = cls; if (txt != null) x.textContent = txt; return x; };
  const hasCoordinates = (event) => event.lat != null && event.lng != null
    && Number.isFinite(Number(event.lat)) && Number.isFinite(Number(event.lng));
  const eventMeta = (event) => {
    const meta = event.meta.filter(Boolean);
    if (!hasCoordinates(event)) meta.push("Location unavailable");
    return meta.join(" · ");
  };

  function mount(target, opts = {}) {
    const host = typeof target === "string" ? document.querySelector(target) : target;
    if (!host) return null;
    const interval = opts.interval || 4500;
    let events = [], i = 0, paused = false;
    host.classList.add("hzt");
    const controls = el("div", "hzt-controls");
    const label = el("span", "hzt-live-label");
    label.append(el("i"), document.createTextNode(opts.title || "LIVE HAZARDS"));
    const count = el("span", "hzt-count", "Loading");
    const allButton = el("button", "hzt-all", "VIEW ALL");
    allButton.setAttribute("aria-label", "View all live hazard events");
    allButton.title = "View all live hazard events";
    allButton.type = "button";
    allButton.disabled = true;
    controls.append(label, count, allButton);
    const stage = el("div", "hzt-stage");
    host.replaceChildren(controls, stage);

    const dialog = el("dialog", "hzt-dialog");
    const dialogHead = el("div", "hzt-dialog-head");
    const dialogTitle = el("strong", "hzt-dialog-title", "LIVE HAZARD EVENTS");
    const closeButton = el("button", "hzt-dialog-close", "Close");
    closeButton.type = "button";
    closeButton.addEventListener("click", () => dialog.close());
    dialogHead.append(dialogTitle, closeButton);
    const dialogList = el("div", "hzt-dialog-list");
    dialog.append(dialogHead, dialogList);
    document.body.append(dialog);
    allButton.addEventListener("click", () => {
      renderAll();
      dialog.showModal();
    });
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) dialog.close();
    });

    function selectEvent(event, index) {
      i = index;
      render();
      if (!hasCoordinates(event)) return;
      if (dialog.open) dialog.close();
      if (opts.onShow) opts.onShow(event);
    }

    function renderAll() {
      dialogTitle.textContent = `LIVE HAZARD EVENTS · ${events.length}`;
      dialogList.replaceChildren();
      if (!events.length) {
        dialogList.append(el("div", "hzt-msg", "No active hazards in the live feeds."));
        return;
      }
      events.forEach((event, index) => {
        const row = el("button", "hzt-all-item");
        row.type = "button";
        row.style.setProperty("--c", COLORS[event.type] || COLORS.disaster);
        const body = el("span", "hzt-body");
        body.append(
          el("span", "hzt-type", LABELS[event.type] || "Alert"),
          el("span", "hzt-title", event.title),
          el("span", "hzt-meta", eventMeta(event)),
        );
        if (!hasCoordinates(event)) row.title = "This feed did not provide coordinates for the event.";
        row.append(el("span", "hzt-dot"), body);
        row.addEventListener("click", () => selectEvent(event, index));
        dialogList.append(row);
      });
    }

    function render() {
      allButton.disabled = events.length === 0;
      count.textContent = events.length ? `${(i % events.length) + 1} / ${events.length}` : "No events";
      if (!events.length) { stage.replaceChildren(el("div", "hzt-msg", "No active hazards in the live feeds.")); return; }
      const e = events[i % events.length];
      const currentIndex = i % events.length;
      const item = el("button", "hzt-item");
      item.type = "button";
      item.style.setProperty("--c", COLORS[e.type] || COLORS.disaster);
      const body = el("div", "hzt-body");
      const top = el("div", "hzt-top");
      top.append(el("span", "hzt-type", LABELS[e.type] || "Alert"), el("span", "hzt-count", `${(i % events.length) + 1}/${events.length}`));
      body.append(top, el("div", "hzt-title", e.title), el("div", "hzt-meta", eventMeta(e)));
      item.append(el("span", "hzt-dot"), body);
      if (!hasCoordinates(e)) item.title = "This feed did not provide coordinates for the event.";
      item.addEventListener("click", () => selectEvent(e, currentIndex));
      stage.replaceChildren(item);
    }

    async function refresh() {
      const [a, q] = await Promise.all([getAlerts(opts.eventsUrl || "/api/events"), getQuakes()]);
      const cutoff = Date.now() - MAX_EVENT_AGE_MS;
      events = [...a, ...q]
        .filter((event) => Number.isFinite(event.timestamp)
          && event.timestamp >= cutoff && event.timestamp <= Date.now())
        .sort((first, second) => second.timestamp - first.timestamp);
      i = 0;
      render();
      if (dialog.open) renderAll();
    }

    host.addEventListener("mouseenter", () => (paused = true));
    host.addEventListener("mouseleave", () => (paused = false));
    setInterval(() => {
      if (paused || dialog.open || stage.contains(document.activeElement) || events.length < 2) return;
      i = (i + 1) % events.length;
      render();
    }, interval);
    refresh();
    setInterval(refresh, 5 * 60 * 1000);
    return { refresh };
  }
  window.HazardTicker = { mount };

  mount("#live-event-widget", {
    onShow: (event) => window.dispatchEvent(new CustomEvent("dg:focus-hazard", { detail: event })),
  });
})();
