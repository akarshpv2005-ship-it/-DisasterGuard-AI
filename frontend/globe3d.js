/* DisasterGuard AI - 3D Globe add-on. */
(() => {
  const LEVELS = {
    high: { label: "High", color: "#ef4444" },
    elevated: { label: "Elevated", color: "#f97316" },
    watch: { label: "Watch", color: "#eab308" },
    low: { label: "Low", color: "#22c55e" },
    unknown: { label: "N/A", color: "#94a3b8" },
  };
  const TYPE_COLORS = {
    earthquake: "#f59e0b", cyclone: "#38bdf8", flood: "#3b82f6",
    wildfire: "#ef4444", landslide: "#a16207", tsunami: "#06b6d4", disaster: "#e879f9",
  };
  const LABELS = {
    cyclone: "Cyclone", earthquake: "Earthquake", flood: "Flood",
    wildfire: "Forest fire", landslide: "Landslide", tsunami: "Tsunami",
  };

  const origFetch = window.fetch.bind(window);

  // Capture the Leaflet map that app.js creates (works even if app.js hides its variables)
  if (window.L && typeof L.map === "function" && !L.__dgHooked) {
    const origMapFactory = L.map;
    L.map = function (...args) {
      const m = origMapFactory.apply(this, args);
      window.__dgMap = m;
      setTimeout(() => { try { renderMapLayer(); } catch (_) {} }, 0);
      return m;
    };
    L.__dgHooked = true;
  }
  let globe = null;
  let selectedHazard = null;
  let focusedPlace = null;
  let state = { data: null, flood: null };
  let globalQuakes = [];
  let globalAlerts = [];

  document.addEventListener("dg-monitor-updated", ({ detail }) => onMonitor(detail));
  document.addEventListener("dg-place-focused", ({ detail }) => {
    focusedPlace = detail;
    selectedHazard = null;
    refreshGlobalLayer();
    focusPlace();
  });

  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }

  function injectStyles() {
    const css = `
      .globe-section{margin:28px 0}
      .globe-layout{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:18px;margin-top:14px}
      .globe-frame{position:relative;min-height:560px;border-radius:20px;overflow:hidden;
        background:radial-gradient(circle at 50% 40%,#0b1b33,#030712 70%);box-shadow:0 10px 40px rgba(2,6,23,.25)}
      .globe-canvas{position:absolute;inset:0}
      .globe-hud{position:absolute;left:14px;top:14px;z-index:2;display:flex;gap:8px;flex-wrap:wrap}
      .globe-hud button{background:rgba(15,23,42,.75);color:#e2e8f0;border:1px solid rgba(148,163,184,.35);
        padding:8px 12px;border-radius:10px;font:600 12px "JetBrains Mono",monospace;cursor:pointer;backdrop-filter:blur(6px)}
      .globe-hud button:hover{border-color:#2dd4bf;color:#2dd4bf}
      .globe-legend{position:absolute;left:14px;bottom:14px;z-index:2;display:flex;gap:10px;flex-wrap:wrap;
        background:rgba(15,23,42,.7);padding:8px 12px;border-radius:10px;color:#cbd5e1;font:500 11px "DM Sans",sans-serif}
      .globe-legend i{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:5px}
      .globe-note{position:absolute;right:14px;bottom:14px;z-index:2;color:#94a3b8;font:500 10px "JetBrains Mono",monospace}
      .globe-global-summary{width:100%;margin-bottom:2px;
        padding:12px;border:1px solid var(--line);border-radius:14px;
        background:var(--panel);backdrop-filter:blur(10px);box-shadow:0 10px 30px rgba(0,0,0,.3);
        pointer-events:none}
      .globe-global-head{display:flex;align-items:center;gap:7px;margin-bottom:9px;color:var(--accent-text);
        font:700 10px "JetBrains Mono",monospace;letter-spacing:.1em}
      .globe-global-dot{width:7px;height:7px;flex:none;border-radius:50%;background:#22c55e;
        box-shadow:0 0 9px rgba(34,197,94,.7);animation:globeLivePulse 1.8s infinite}
      .globe-global-stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px}
      .globe-global-stat{min-width:0;padding:8px 7px;border:1px solid rgba(148,163,184,.16);
        border-radius:9px;background:rgba(15,23,42,.62)}
      .globe-global-stat strong{display:block;color:#f1f5f9;font:700 19px "Space Grotesk",sans-serif}
      .globe-global-stat span{display:block;margin-top:2px;color:#aab8c7;font:500 9px/1.3 "DM Sans",sans-serif}
      .globe-global-status{margin:8px 1px 0;color:#9aabba;font:500 9px "JetBrains Mono",monospace}
      .globe-global-status[data-state="error"]{color:#fca5a5}
      @keyframes globeLivePulse{70%{box-shadow:0 0 0 7px rgba(34,197,94,0)}100%{box-shadow:0 0 0 0 rgba(34,197,94,0)}}
      .globe-panel{padding:18px;display:flex;flex-direction:column;gap:14px;border-radius:20px}
      .globe-panel h3{margin:0;font:700 15px "Space Grotesk",sans-serif}
      .gh-list{display:flex;flex-direction:column;gap:8px}
      .gh-row{display:flex;justify-content:space-between;align-items:center;padding:9px 12px;border-radius:12px;
        border:1px solid rgba(100,116,139,.25);background:transparent;cursor:pointer;font:600 13px "DM Sans",sans-serif;color:inherit}
      .gh-row:hover{border-color:var(--accent)}
      .gh-pill{padding:3px 10px;border-radius:999px;font:700 11px "JetBrains Mono",monospace;color:#fff}
      .gf-card{border:1px solid var(--line-strong);border-radius:14px;padding:12px}
      .gf-top{display:flex;justify-content:space-between;align-items:baseline}
      .gf-big{font:700 28px "Space Grotesk",sans-serif}
      .gf-bar{height:8px;border-radius:6px;background:rgba(100,116,139,.25);margin:8px 0;overflow:hidden}
      .gf-bar>div{height:100%;border-radius:6px;transition:width .6s}
      .gf-meta{font:500 12px "DM Sans",sans-serif;opacity:.8;line-height:1.5}
      .gf-tag{font:600 10px "JetBrains Mono",monospace;letter-spacing:.08em;opacity:.7}
      .dg-live-toggle{margin-right:10px;border:1px solid rgba(45,212,191,.45);border-radius:999px;padding:5px 11px;background:rgba(45,212,191,.1);
        color:var(--accent-text);font:700 10px "JetBrains Mono",monospace;letter-spacing:.08em;cursor:pointer}
      .dg-live-toggle[aria-pressed="false"]{opacity:.55}
      .dg-spot-wrap{background:none;border:0}
      .dg-spot{position:relative;display:block;width:44px;height:44px}
      .dg-spot i{position:absolute;inset:0;border-radius:50%;border:2px solid var(--c);animation:dgSpot 1.6s infinite}
      .dg-spot b{position:absolute;left:50%;top:50%;width:14px;height:14px;margin:-7px;border-radius:50%;background:var(--c);box-shadow:0 0 14px var(--c)}
      .dg-spot{cursor:pointer}
      .dg-spot em{position:absolute;left:50%;top:100%;transform:translateX(-50%);margin-top:2px;padding:1px 6px;border-radius:4px;
        background:#0b1b2b;color:var(--c);border:1px solid var(--c);font:700 9px "JetBrains Mono",monospace;letter-spacing:.12em;font-style:normal;white-space:nowrap}
      .dg-pop-actions{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}
      .dg-pop-btn{padding:5px 9px;border-radius:6px;border:1px solid var(--line-strong);background:#203653;color:var(--accent-text);
        font:700 10px "JetBrains Mono",monospace;letter-spacing:.06em;cursor:pointer}
      .dg-pop-btn:hover{background:#294b79}
      @keyframes dgSpot{from{transform:scale(.3);opacity:1}to{transform:scale(1.15);opacity:0}}
      .g-local-row{display:flex;align-items:center;gap:8px;margin-top:6px;font:500 12px "DM Sans",sans-serif}
      .g-local-row i{width:9px;height:9px;border-radius:50%;flex:none}
      .g-detail{font:500 12px "DM Sans",sans-serif;opacity:.85;line-height:1.5}
      @media(max-width:1000px){.globe-layout{grid-template-columns:1fr}.globe-frame{min-height:420px}}
      @media(max-width:700px){.globe-global-summary{padding:9px}
        .globe-global-stats{gap:5px}.globe-global-stat{padding:6px}.globe-global-stat strong{font-size:17px}
        .globe-global-status{font-size:8px}}
    `;
    const s = document.createElement("style");
    s.textContent = css;
    document.head.appendChild(s);
  }

  function buildSection() {
    const sec = el("section", "globe-section");
    sec.id = "globe-view";

    const head = el("div", "section-heading");
    const left = document.createElement("div");
    left.append(el("p", "eyebrow", "01B / 3D GLOBE VIEW"), el("h2", "", "Planetary Hazard Globe"));
    head.append(left);

    const layout = el("div", "globe-layout");
    const frame = el("div", "globe-frame");
    const canvas = el("div", "globe-canvas");
    canvas.id = "globe-canvas";

    const hud = el("div", "globe-hud");
    const rotateBtn = el("button", "", "Auto-rotate: ON");
    rotateBtn.id = "globe-rotate";
    rotateBtn.type = "button";
    const homeBtn = el("button", "", "Back to sector");
    homeBtn.type = "button";
    hud.append(rotateBtn, homeBtn);

    const legend = el("div", "globe-legend");
    for (const [k, v] of Object.entries(TYPE_COLORS)) {
      if (k === "disaster") continue;
      const s = document.createElement("span");
      const dot = document.createElement("i");
      dot.style.background = v;
      s.append(dot, document.createTextNode(LABELS[k] || k));
      legend.append(s);
    }
    const globalSummary = el("aside", "globe-global-summary");
    globalSummary.setAttribute("aria-label", "Live global hazard summary");
    const globalHead = el("div", "globe-global-head");
    globalHead.append(el("i", "globe-global-dot"), document.createTextNode("LIVE GLOBAL HAZARDS"));
    const globalStats = el("div", "globe-global-stats");
    for (const [id, label] of [
      ["global-earthquakes", "Quakes 24h"],
      ["global-strong-quakes", "M5+ quakes"],
      ["global-gdacs-alerts", "GDACS alerts"],
    ]) {
      const stat = el("div", "globe-global-stat");
      stat.append(el("strong", "", "—"), el("span", "", label));
      stat.querySelector("strong").id = id;
      globalStats.append(stat);
    }
    const globalStatus = el("div", "globe-global-status", "Loading USGS and GDACS feeds…");
    globalStatus.id = "globe-global-status";
    globalStatus.setAttribute("aria-live", "polite");
    globalSummary.append(globalHead, globalStats, globalStatus);
    frame.append(canvas, hud, legend, el("div", "globe-note", "BARS = LIVE QUAKES (USGS 24H) · DRAG TO ROTATE"));

    const panel = el("aside", "globe-panel glass-panel");
    panel.id = "globe-panel";
    panel.append(globalSummary, el("h3", "", "Hazard levels"), el("div", "gh-list"));
    panel.querySelector(".gh-list").id = "gh-list";
    const localBox = el("div", "gf-card g-local");
    localBox.id = "g-local";
    panel.append(localBox);
    const flood = el("div", "gf-card");
    flood.id = "gf-card";
    panel.append(flood);
    const detail = el("div", "g-detail", "Click a marker on the globe to inspect it.");
    detail.id = "g-detail";
    panel.append(detail);

    layout.append(frame, panel);
    sec.append(head, layout);

    const anchor = document.querySelector("#map-view");
    if (anchor) anchor.after(sec); else document.querySelector(".content")?.prepend(sec);

    rotateBtn.addEventListener("click", () => {
      if (!globe) return;
      const c = globe.controls();
      c.autoRotate = !c.autoRotate;
      rotateBtn.textContent = `Auto-rotate: ${c.autoRotate ? "ON" : "OFF"}`;
    });
    homeBtn.addEventListener("click", () => {
      selectedHazard = null;
      refreshGlobalLayer();
      document.querySelector("#g-detail").textContent = "Click a marker on the globe to inspect it.";
      focusSector();
    });
    renderFloodCard(null);
    return canvas;
  }

  function loadGlobeLib() {
    return new Promise((resolve, reject) => {
      if (window.Globe) return resolve();
      const s = document.createElement("script");
      s.src = "https://unpkg.com/globe.gl@2.33.1/dist/globe.gl.min.js";
      s.onload = resolve;
      s.onerror = () => reject(new Error("globe.gl failed to load"));
      document.head.appendChild(s);
    });
  }

  async function init() {
    injectStyles();
    startEnhancer();
    addUserChip();
    const canvas = buildSection();
    const metaBox = document.querySelector(".map-heading-meta");
    if (metaBox) {
      const tog = el("button", "dg-live-toggle", "LIVE EVENTS: ON");
      tog.type = "button";
      tog.setAttribute("aria-pressed", "true");
      tog.addEventListener("click", () => {
        liveOn = !liveOn;
        tog.textContent = `LIVE EVENTS: ${liveOn ? "ON" : "OFF"}`;
        tog.setAttribute("aria-pressed", String(liveOn));
        renderMapLayer();
      });
      metaBox.prepend(tog);
    }
    let tries = 0;
    const mapWait = setInterval(() => { renderMapLayer(); if ((getMap() && liveLayer) || ++tries > 40) clearInterval(mapWait); }, 500);
    loadGlobalSummary();
    setInterval(loadGlobalSummary, 5 * 60 * 1000);
    try {
      await loadGlobeLib();
    } catch (e) {
      canvas.append(el("p", "g-detail", "3D library could not load. Check your internet connection."));
      return;
    }
    const IMG = "https://unpkg.com/three-globe@2.31.1/example/img/";
    globe = window.Globe()(canvas)
      .globeImageUrl(IMG + "earth-blue-marble.jpg")
      .bumpImageUrl(IMG + "earth-topology.png")
      .backgroundImageUrl(IMG + "night-sky.png")
      .atmosphereColor("#2dd4bf")
      .atmosphereAltitude(0.22)
      .width(canvas.clientWidth).height(canvas.clientHeight)
      .pointLat("lat").pointLng("lng").pointColor("color")
      .pointAltitude("alt").pointRadius("radius")
      .pointLabel((d) => `<b>${escapeHtml(d.title)}</b><br>${escapeHtml(d.sub || "")}`)
      .onPointClick(showDetail)
      .ringLat("lat").ringLng("lng").ringColor((d) => () => d.color)
      .ringMaxRadius("maxR").ringPropagationSpeed("speed").ringRepeatPeriod("period")
      .arcColor("color").arcDashLength(0.45).arcDashGap(0.25).arcDashAnimateTime(2600).arcStroke(0.4)
      .labelLat("lat").labelLng("lng").labelText("text").labelSize(1.3).labelDotRadius(0.45)
      .labelColor(() => "#5eead4").labelAltitude(0.1).labelResolution(2);
    const c = globe.controls();
    c.autoRotate = true;
    c.autoRotateSpeed = 0.45;
    c.enableDamping = true;
    new ResizeObserver(() => globe.width(canvas.clientWidth).height(canvas.clientHeight)).observe(canvas);
    globe.pointOfView({ lat: 20, lng: 78, altitude: 2.4 }, 0);
    refreshGlobalLayer();
    if (!focusedPlace && !selectedHazard) focusSector();
    focusPlace();
    focusSelectedHazard();
  }

  function escapeHtml(t) {
    return String(t ?? "").replace(/[&<>"']/g, (m) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
  }

  function onMonitor(data) {
    const loc = data.location || {};
    if (focusedPlace && (focusedPlace.latitude !== loc.latitude || focusedPlace.longitude !== loc.longitude)) {
      focusedPlace = null;
    }
    state.data = data;
    if (globe) render(data, Boolean(focusedPlace));
    if (loc.latitude !== undefined) fetchFlood(loc.latitude, loc.longitude);
  }

  function setGlobalMetric(id, value) {
    const target = document.querySelector(`#${id}`);
    if (target) target.textContent = value == null ? "—" : String(value);
  }

  function updateGlobalStatus(usgsAvailable, gdacsAvailable) {
    const status = document.querySelector("#globe-global-status");
    if (!status) return;
    const sources = [
      `USGS ${usgsAvailable ? "live" : "unavailable"}`,
      `GDACS ${gdacsAvailable ? "live" : "unavailable"}`,
    ];
    status.textContent = `${sources.join(" · ")} · Updated ${new Date().toLocaleTimeString()}`;
    status.dataset.state = usgsAvailable && gdacsAvailable ? "live" : "error";
  }

  async function loadGlobalSummary() {
    let usgsAvailable = false;
    let gdacsAvailable = false;
    const usgsRequest = (async () => {
      const response = await origFetch("https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson");
      if (!response.ok) throw new Error(`USGS returned ${response.status}`);
      const payload = await response.json();
      const quakes = Array.isArray(payload.features)
        ? payload.features.filter((feature) => feature.geometry && feature.properties?.mag != null)
        : [];
      globalQuakes = quakes.map((f) => ({
        id: f.id, lat: f.geometry.coordinates[1], lng: f.geometry.coordinates[0], mag: f.properties.mag,
        place: f.properties.place || "Unknown location", time: f.properties.time, tsunami: f.properties.tsunami === 1,
      }));
      setGlobalMetric("global-earthquakes", quakes.length);
      setGlobalMetric("global-strong-quakes", quakes.filter((feature) => feature.properties.mag >= 5).length);
      usgsAvailable = true;
    })().catch((error) => {
      setGlobalMetric("global-earthquakes", null);
      setGlobalMetric("global-strong-quakes", null);
      console.error("Could not load the USGS globe summary.", error);
    });
    const gdacsRequest = (async () => {
      const response = await origFetch("/api/events");
      if (!response.ok) throw new Error(`GDACS returned ${response.status}`);
      const payload = await response.json();
      if (!Array.isArray(payload.alerts)) throw new Error("GDACS returned an invalid alert list");
      globalAlerts = payload.alerts;
      setGlobalMetric("global-gdacs-alerts", payload.alerts.length);
      gdacsAvailable = true;
    })().catch((error) => {
      setGlobalMetric("global-gdacs-alerts", null);
      console.error("Could not load the GDACS globe summary.", error);
    });
    await Promise.all([usgsRequest, gdacsRequest]);
    refreshGlobalLayer();
    updateGlobalStatus(usgsAvailable, gdacsAvailable);
  }

  async function fetchFlood(lat, lon) {
    renderFloodCard("loading");
    try {
      const r = await origFetch(`/api/predict/flood?latitude=${lat}&longitude=${lon}`);
      if (!r.ok) throw new Error(r.status);
      state.flood = await r.json();
      renderFloodCard(state.flood);
      enhanceFloodUI();
      if (state.data && globe) render(state.data, true);
    } catch (e) {
      state.flood = null;
      renderFloodCard("error");
    }
  }

  function renderFloodCard(f) {
    const box = document.querySelector("#gf-card");
    if (!box) return;
    box.replaceChildren();
    box.append(el("div", "gf-tag", "AI MODEL · XGBOOST"));
    if (f === "loading" || f === null) {
      box.append(el("div", "gf-meta", "Running flood model…"));
      return;
    }
    if (f === "error") {
      box.append(el("div", "gf-meta", "Flood model endpoint unavailable. Is /api/predict/flood added in app.py?"));
      return;
    }
    const lvl = LEVELS[String(f.level || "").toLowerCase()] || LEVELS.unknown;
    const top = el("div", "gf-top");
    top.append(el("span", "gf-big", `${f.risk_percent}%`), el("span", "gh-pill", lvl.label));
    top.lastChild.style.background = lvl.color;
    const bar = el("div", "gf-bar");
    const fill = document.createElement("div");
    fill.style.width = `${Math.min(100, f.risk_percent)}%`;
    fill.style.background = lvl.color;
    bar.append(fill);
    const rain = f.rain_mm || {};
    box.append(
      el("div", "gf-meta", "Flood Risk (rainfall-based)"), top, bar,
      el("div", "gf-meta", `Rain today ${rain.today} mm · 3 days ${rain.last_3_days} mm · 10 days ${rain.last_10_days} mm`),
      el("div", "gf-meta", f.note || ""),
    );
  }

  function floodLevelKey() {
    return state.flood ? String(state.flood.level || "").toLowerCase() : null;
  }

  const magCol = (m) => m >= 6 ? "#f472b6" : m >= 4.5 ? "#ef4444" : m >= 3 ? "#fb923c" : "#fde047";
  const ringRgb = (m) => m >= 6 ? "244,114,182" : m >= 4.5 ? "239,68,68" : "251,146,60";
  const alertKey = (a) => `${a.title}|${Number(a.latitude ?? a.lat)}`;

  // Live worldwide events (USGS quakes as bars, GDACS alerts as markers)
  function globalPoints(localIds, localAlertKeys) {
    const pts = [];
    for (const q of globalQuakes) {
      const local = localIds.has(q.id);
      pts.push({
        lat: q.lat, lng: q.lng, color: magCol(q.mag), alt: 0.012 + q.mag * 0.012,
        radius: (0.16 + q.mag * 0.05) * (local ? 1.5 : 1),
        title: `M${q.mag.toFixed(1)} earthquake`, sub: q.place, type: "earthquake", mag: q.mag, local, global: true,
        info: `M${q.mag.toFixed(1)} · ${q.place} · ${new Date(q.time).toLocaleString()} · USGS${q.tsunami ? " · tsunami flag" : ""}`,
      });
    }
    for (const a of globalAlerts) {
      const la = Number(a.latitude ?? a.lat), lo = Number(a.longitude ?? a.lon ?? a.lng);
      if (!Number.isFinite(la) || !Number.isFinite(lo)) continue;
      const type = LABELS[a.type] ? a.type : "disaster";
      pts.push({
        lat: la, lng: lo, color: TYPE_COLORS[type] || TYPE_COLORS.disaster, alt: 0.06, radius: 0.55,
        title: a.title || "GDACS alert", sub: `${a.type || "alert"} · ${a.alert_level || ""}`, type, global: true,
        local: localAlertKeys.has(alertKey(a)), info: `${a.title} · ${a.alert_level || ""} · GDACS`,
      });
    }
    if (selectedHazard) pts.push(selectedHazard);
    return pts;
  }

  function quakeRings(pts) {
    return pts.filter((p) => p.type === "earthquake" && (p.mag >= 4.5 || p.local)).map((p) => ({
      lat: p.lat, lng: p.lng, color: `rgba(${ringRgb(p.mag || 3)},0.8)`, maxR: p.local ? 4 : 3, speed: 2, period: 1400,
    }));
  }

  // ---------- live events on the Leaflet map (Street / Satellite / Terrain) ----------
  let liveLayer = null, liveOn = true, spot = null, watchArea = null;
  const getMap = () => window.__dgMap || (typeof map !== "undefined" && map && map.getPane ? map : null);
  function popupNode(title, lines) {
    const box = el("div", "event-popup");
    box.append(el("strong", "event-popup-title", title));
    for (const line of lines) {
      const row = el("div", "event-popup-row");
      row.append(el("span", "", line));
      box.append(row);
    }
    return box;
  }
  function renderMapLayer() {
    const m = getMap();
    if (!m || !window.L) return;
    if (!liveLayer) liveLayer = L.layerGroup();
    liveLayer.clearLayers();
    for (const q of globalQuakes) {
      const c = L.circleMarker([q.lat, q.lng], {
        radius: 3 + q.mag * 1.6, color: magCol(q.mag), weight: 1, fillColor: magCol(q.mag), fillOpacity: 0.45,
      });
      c.bindPopup(popupNode(`M${q.mag.toFixed(1)} earthquake`,
        [q.place, new Date(q.time).toLocaleString(), `USGS${q.tsunami ? " · tsunami flag" : ""}`]), { maxWidth: 260 });
      c.addTo(liveLayer);
    }
    for (const a of globalAlerts) {
      const la = Number(a.latitude ?? a.lat), lo = Number(a.longitude ?? a.lon ?? a.lng);
      if (!Number.isFinite(la) || !Number.isFinite(lo)) continue;
      const type = LABELS[a.type] ? a.type : "disaster";
      const col = TYPE_COLORS[type] || TYPE_COLORS.disaster;
      const c = L.circleMarker([la, lo], { radius: 10, color: col, weight: 2, fillColor: col, fillOpacity: 0.25 });
      c.bindPopup(popupNode(a.title || "GDACS alert", [LABELS[type] || "Alert", a.alert_level ? `${a.alert_level} alert` : "", "GDACS"].filter(Boolean)), { maxWidth: 260 });
      c.addTo(liveLayer);
    }
    if (liveOn && !m.hasLayer(liveLayer)) liveLayer.addTo(m);
    if (!liveOn && m.hasLayer(liveLayer)) m.removeLayer(liveLayer);
  }

  function zoomToSpot(la, lo) {
    const m = getMap();
    if (!m) return;
    const sat = [...document.querySelectorAll(".leaflet-control-layers-base input[type=radio]")]
      .find((r) => /satellite/i.test(r.parentElement?.textContent || ""));
    const street = [...document.querySelectorAll(".leaflet-control-layers-base input[type=radio]")].find((r) => r.checked);
    if (sat && street && street !== sat) sat.click();   // satellite view for an accurate look
    m.flyTo([la, lo], 12, { duration: 1.4 });
  }
  function lockSector(la, lo) {
    const lat = document.querySelector("#latitude"), lon = document.querySelector("#longitude");
    if (!lat || !lon) return;
    lat.value = la.toFixed(5); lon.value = lo.toFixed(5);
    const f = document.querySelector("#location-form");
    if (f && f.requestSubmit) {
      selectedHazard = null;
      f.requestSubmit();
    }
  }

  // clicking a live-event notification: fly the map there and spotlight the event
  window.addEventListener("dg:focus-hazard", (event) => {
    const d = event.detail || {};
    const la = Number(d.lat), lo = Number(d.lng);
    if (!Number.isFinite(la) || !Number.isFinite(lo)) return;
    setTimeout(() => {   // run after app.js's own handler so ours is the final view
      const m = getMap();
      if (!m || !window.L) return;
      document.querySelector("#map-view")?.scrollIntoView({ behavior: "smooth", block: "start" });
      if (spot) m.removeLayer(spot);
      if (watchArea) m.removeLayer(watchArea);
      const color = TYPE_COLORS[d.type] || TYPE_COLORS.disaster;
      watchArea = L.circle([la, lo], { radius: 30000, color, weight: 1.5, dashArray: "6 6", fillColor: color, fillOpacity: 0.06, interactive: false }).addTo(m);
      spot = L.marker([la, lo], {
        icon: L.divIcon({ className: "dg-spot-wrap", html: `<span class="dg-spot" style="--c:${color}"><i></i><b></b><em>WATCH</em></span>`, iconSize: [44, 44], iconAnchor: [22, 22] }),
        zIndexOffset: 2000, keyboard: false,
      }).addTo(m);
      const box = popupNode(d.title || "Live hazard event", (d.meta || []).filter(Boolean));
      const acts = el("div", "dg-pop-actions");
      const zb = el("button", "dg-pop-btn", "ZOOM TO EVENT");
      zb.type = "button"; zb.addEventListener("click", () => zoomToSpot(la, lo));
      const gb = el("button", "dg-pop-btn", "VIEW ON 3D GLOBE");
      gb.type = "button";
      gb.addEventListener("click", () => {
        document.querySelector("#globe-view")?.scrollIntoView({ behavior: "smooth", block: "start" });
        focusSelectedHazard();
      });
      const lb = el("button", "dg-pop-btn", "LOCK AS WATCH SECTOR");
      lb.type = "button"; lb.addEventListener("click", () => lockSector(la, lo));
      acts.append(zb, gb, lb); box.append(acts);
      spot.bindPopup(box, { maxWidth: 300 }).openPopup();
      spot.on("click", () => zoomToSpot(la, lo));   // clicking the WATCH marker zooms in accurately
      m.flyTo([la, lo], Math.max(Math.min(m.getZoom(), 6), 5), { duration: 1.0 });
    }, 150);
  });

  function refreshGlobalLayer() {
    renderMapLayer();
    if (!globe) return;
    if (focusedPlace && (focusedPlace.latitude !== state.data?.location?.latitude
      || focusedPlace.longitude !== state.data?.location?.longitude)) {
      render({ location: focusedPlace }, true);
      return;
    }
    if (state.data) { render(state.data, true); return; }
    const pts = globalPoints(new Set(), new Set());
    globe.pointsData(pts);
    globe.ringsData(quakeRings(pts));
  }

  function renderLocal(data) {
    const box = document.querySelector("#g-local");
    if (!box) return;
    box.replaceChildren();
    const loc = data.location || {};
    box.append(el("div", "gf-tag", `IN YOUR SECTOR · ${loc.radius_km || 250} KM`));
    const reps = [...(data.nearby_reports || [])]
      .sort((x, y) => (x.distance_km ?? 1e9) - (y.distance_km ?? 1e9)).slice(0, 4);
    if (!reps.length) {
      box.append(el("div", "gf-meta", "No hazard reports inside this radius right now. Screening information only, not an all-clear."));
      return;
    }
    for (const r of reps) {
      const type = LABELS[r.type] ? r.type : "disaster";
      const row = el("div", "g-local-row");
      const dot = document.createElement("i");
      dot.style.background = TYPE_COLORS[type] || TYPE_COLORS.disaster;
      row.append(dot, el("span", "", `${LABELS[type] || "Alert"}${r.magnitude != null ? ` M${r.magnitude}` : ""} · ${r.distance_km} km away`));
      row.title = r.title || "";
      box.append(row);
    }
  }

  function render(data, keepView) {
    const loc = data.location || {};
    const lat = Number(loc.latitude), lng = Number(loc.longitude);
    const radiusDeg = Math.max(1, Number(loc.radius_km || 250) / 111);
    const localQuakes = data.earthquakes || [];
    const localAlerts = data.alerts || [];

    const points = globalPoints(new Set(localQuakes.map((q) => q.id)), new Set(localAlerts.map(alertKey)));

    // local events that the worldwide feeds did not already include
    const haveQuake = new Set(globalQuakes.map((q) => q.id));
    for (const q of localQuakes) {
      if (q.latitude == null || q.longitude == null || haveQuake.has(q.id)) continue;
      const mag = Number(q.magnitude) || 2.5;
      points.push({
        lat: q.latitude, lng: q.longitude, color: magCol(mag), alt: 0.02 + mag * 0.015, radius: 0.25 + mag * 0.08,
        title: q.title || `M${mag} earthquake`, sub: `${q.distance_km} km from sector`, type: "earthquake", mag, local: true,
        info: `${q.title || "Earthquake"} · M${mag} · ${q.distance_km} km away · USGS`,
      });
    }
    const haveAlert = new Set(globalAlerts.map(alertKey));
    for (const a of localAlerts) {
      const alat = a.latitude ?? a.lat, alng = a.longitude ?? a.lon ?? a.lng;
      if (alat == null || alng == null || haveAlert.has(alertKey(a))) continue;
      const type = LABELS[a.type] ? a.type : "disaster";
      points.push({
        lat: Number(alat), lng: Number(alng), color: TYPE_COLORS[type] || TYPE_COLORS.disaster,
        alt: 0.06, radius: 0.6, title: a.title || "GDACS alert", sub: `${a.type || "alert"} · ${a.alert_level || ""}`,
        type, local: true, info: `${a.title} · ${a.alert_level || ""} · GDACS`,
      });
    }

    // Your sector marker (coloured by the flood model when available)
    const fl = LEVELS[floodLevelKey()] || { color: "#2dd4bf" };
    points.push({
      lat, lng, color: fl.color, alt: 0.08, radius: 0.9, title: "Watch sector",
      sub: `${lat.toFixed(3)}, ${lng.toFixed(3)}`, type: "center",
      info: `Watch sector ${lat.toFixed(4)}, ${lng.toFixed(4)} · radius ${loc.radius_km} km`,
    });
    globe.pointsData(points);
    const placeName = focusedPlace?.latitude === lat && focusedPlace?.longitude === lng ? focusedPlace.name : null;
    globe.labelsData([{ lat, lng, text: placeName || "YOUR SECTOR" }]);

    // Rings: sector radius + pulses on strong or nearby quakes
    globe.ringsData([{ lat, lng, color: "rgba(45,212,191,0.8)", maxR: radiusDeg, speed: 1.2, period: 1800 }, ...quakeRings(points)]);

    // Arcs: only events that are inside your sector
    globe.arcsData(points.filter((p) => p.local && p.type !== "center").slice(0, 40).map((p) => ({
      startLat: p.lat, startLng: p.lng, endLat: lat, endLng: lng, color: [p.color, "#2dd4bf"],
    }))).arcStartLat("startLat").arcStartLng("startLng").arcEndLat("endLat").arcEndLng("endLng");

    if (data.nearby_reports) renderLocal(data);
    else document.querySelector("#g-local")?.replaceChildren();
    renderHazardList(data.hazards || []);
    if (!keepView && !selectedHazard) focusSector();
  }

  function renderHazardList(hazards) {
    const list = document.querySelector("#gh-list");
    list.replaceChildren();
    for (const h of hazards) {
      const lvl = LEVELS[h.level] || LEVELS.unknown;
      const row = el("button", "gh-row");
      row.type = "button";
      const pill = el("span", "gh-pill", lvl.label);
      pill.style.background = lvl.color;
      row.append(el("span", "", LABELS[h.type] || h.type), pill);
      row.addEventListener("click", () => {
        const d = document.querySelector("#g-detail");
        d.textContent = `${LABELS[h.type] || h.type}: ${h.summary || ""} (${h.source || ""})`;
        const p = (globe.pointsData() || []).find((x) => x.type === h.type);
        if (p) globe.pointOfView({ lat: p.lat, lng: p.lng, altitude: 1.4 }, 1000);
      });
      list.append(row);
    }
  }

  function showDetail(p) {
    document.querySelector("#g-detail").textContent = p.info || p.title;
    globe.pointOfView({ lat: p.lat, lng: p.lng, altitude: 1.4 }, 900);
  }

  function focusSector() {
    const loc = focusedPlace || state.data?.location;
    if (!globe || !loc) return;
    globe.pointOfView({ lat: Number(loc.latitude), lng: Number(loc.longitude), altitude: 1.7 }, 1200);
  }

  function focusPlace() {
    if (!focusedPlace) return;
    const panel = document.querySelector("#g-detail");
    if (panel) panel.textContent = focusedPlace.name;
    if (!globe) return;
    globe.controls().autoRotate = false;
    document.querySelector("#globe-rotate").textContent = "Auto-rotate: OFF";
    focusSector();
  }

  function focusSelectedHazard() {
    if (!selectedHazard) return;
    const panel = document.querySelector("#g-detail");
    if (panel) panel.textContent = selectedHazard.info;
    if (!globe) return;
    globe.controls().autoRotate = false;
    document.querySelector("#globe-rotate").textContent = "Auto-rotate: OFF";
    const { lat, lng } = selectedHazard;
    globe.pointOfView({ lat, lng, altitude: 1.5 }, 1000);
  }

  window.addEventListener("dg:focus-hazard", (event) => {
    const { lat, lng, type, title = "Live hazard event", meta = [] } = event.detail || {};
    if (lat == null || lng == null || !Number.isFinite(Number(lat)) || !Number.isFinite(Number(lng))) return;
    selectedHazard = {
      lat: Number(lat), lng: Number(lng), title,
      color: TYPE_COLORS[type] || TYPE_COLORS.disaster,
      alt: 0.14, radius: 0.85, sub: "Selected live hazard",
      info: [title, ...meta.filter(Boolean)].join(" · "),
    };
    refreshGlobalLayer();
    focusSelectedHazard();
  });

  // ---- Show the ML flood result in the existing Hazard Screening + AI pipeline sections ----
  let enhancing = false;
  function enhanceFloodUI() {
    if (enhancing) return;
    enhancing = true;
    try {
      const f = state.flood;
      if (!f) return;
      const lvl = LEVELS[String(f.level || "").toLowerCase()] || LEVELS.unknown;
      const pct = Number(f.risk_percent);

      document.querySelectorAll("#hazard-grid .hazard-card").forEach((card) => {
        const name = card.querySelector(".hazard-name")?.textContent?.trim();
        if (name !== "Flood") return;
        let row = card.querySelector(".ml-flood-row");
        if (!row) {
          row = el("div", "ml-flood-row");
          const footer = card.querySelector(".hazard-card-footer");
          footer ? card.insertBefore(row, footer) : card.append(row);
        }
        row.replaceChildren();
        row.style.cssText = "margin:8px 0;padding:8px 10px;border-radius:10px;border:1px solid " + lvl.color;
        const t = el("div", "", `AI model · Flood Risk (rainfall-based): ${pct}% ${lvl.label}`);
        t.style.cssText = "font:700 12px 'DM Sans',sans-serif";
        const rain = f.rain_mm || {};
        const d = el("div", "", `Past rain: today ${rain.today} mm · 3 d ${rain.last_3_days} mm · 10 d ${rain.last_10_days} mm`);
        d.style.cssText = "font:500 11px 'DM Sans',sans-serif;opacity:.8;margin-top:3px";
        row.append(t, d);
      });

      document.querySelectorAll("#model-status-grid .model-status-item").forEach((item) => {
        const label = item.querySelector("strong")?.textContent?.trim();
        if (label !== "Flood") return;
        const status = item.querySelector("span:last-child");
        if (status) {
          status.textContent = `${pct}% · ${lvl.label} (XGBoost live)`;
          status.style.color = lvl.color;
          status.style.fontWeight = "700";
        }
      });
      const badge = document.querySelector(".not-connected-badge");
      if (badge) badge.textContent = "FLOOD: XGBOOST LIVE · OTHERS: RULE-BASED";
    } finally {
      enhancing = false;
    }
  }

  function startEnhancer() {
    const targets = ["#hazard-grid", "#model-status-grid"].map((q) => document.querySelector(q)).filter(Boolean);
    const obs = new MutationObserver(() => { if (!enhancing) enhanceFloodUI(); });
    targets.forEach((t) => obs.observe(t, { childList: true }));
  }

  // ---- Signed-in user chip + logout (only appears if the login system is installed) ----
  async function addUserChip() {
    try {
      const r = await origFetch("/api/auth/me");
      if (r.status === 401) {
        location.replace("/login");
        return;
      }
      if (!r.ok) throw new Error(`Could not check the signed-in user (${r.status}).`);
      const { username } = await r.json();
      const tools = document.querySelector(".topbar-tools");
      if (!tools) return;
      const b = el("button", "refresh-button", `${username} · Logout`);
      b.id = "user-chip";
      b.type = "button";
      b.addEventListener("click", async () => {
        if (!window.confirm("Log out of DisasterGuard AI?")) return;
        b.disabled = true;
        try {
          const logoutResponse = await origFetch("/api/auth/logout", { method: "POST" });
          if (!logoutResponse.ok) {
            throw new Error(`The server could not end the session (${logoutResponse.status}).`);
          }
          location.replace("/login");
        } catch (error) {
          b.disabled = false;
          window.alert(error instanceof Error ? error.message : "Could not log out. Please try again.");
        }
      });
      tools.append(b);
    } catch (error) {
      console.error("Could not load the signed-in user control.", error);
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
