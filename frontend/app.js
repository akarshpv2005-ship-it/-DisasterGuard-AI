window.addEventListener("pageshow", (event) => {
  if (!event.persisted) return;
  fetch("/api/auth/me", { cache: "no-store" })
    .then((response) => {
      if (!response.ok) location.replace("/login");
    })
    .catch(() => location.replace("/login"));
});

  const form = document.querySelector("#location-form");
  const latitudeInput = document.querySelector("#latitude");
  const longitudeInput = document.querySelector("#longitude");
  const radiusInput = document.querySelector("#radius");
  const hazardGrid = document.querySelector("#hazard-grid");
  const eventIcons = {
    cyclone: "◉",
    earthquake: "⌁",
    flood: "≈",
    wildfire: "♨",
    landslide: "◢",
    tsunami: "≋",
  };
  const hazardLabels = {
    cyclone: "Cyclone",
    earthquake: "Earthquake",
    flood: "Flood",
    wildfire: "Forest fire",
    landslide: "Landslide",
    tsunami: "Tsunami",
  };
  const markerColors = {
    flood: "#42a5ff",
    cyclone: "#b789ff",
    earthquake: "#ff9b52",
    landslide: "#fbbf24",
    wildfire: "#ff5d63",
    tsunami: "#55e6e2",
    unknown: "#a9bac8",
  };
  const levelLabels = {
    low: "Low",
    watch: "Moderate",
    elevated: "High",
    high: "Critical",
    unknown: "Unknown",
  };
  const tiles = {};
  const hazardPaths = {
    cyclone: "M3 13c0-5 4-9 9-9 4 0 7 3 7 7s-3 6-6 6c-2 0-4-2-4-4s1-3 3-3 M21 11c0 5-4 9-9 9",
    earthquake: "M2 12h4l3-8 5 16 3-8h5",
    flood: "M2 8q2.5-4 5 0t5 0t5 0t5 0 M2 13q2.5-4 5 0t5 0t5 0t5 0 M2 18q2.5-4 5 0t5 0t5 0t5 0",
    wildfire: "M12 22c-4 0-7-3-7-7 0-3 2-5 3-6 0 3 3 3 3 0 0-2 1-5 4-7-1 5 4 7 4 13 0 4-3 7-7 7z",
    landslide: "m2 20 8-15 6 9 M14 20h8 M17 14h2v2h-2z M20 17h2v2h-2z",
    tsunami: "M2 19h20 M2 16c6 0 5-10 12-10 4 0 6 2 6 5-2-2-6-1-6 2 0 2 2 3 4 3h4",
    unknown: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M12 8v5 m0 3h.01",
  };

  function hazardGlyph(type) {
    const path = Object.hasOwn(hazardPaths, type) ? hazardPaths[type] : hazardPaths.unknown;
    return `<svg class="ui-icon" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${path}"/></svg>`;
  }

  let map;
  let markerLayer;
  let watchCircle;
  let watchMarker;
  let mapEvents = [];
  let currentHazards = [];
  let currentReports = [];
  let selectedEvent;
  let activeHazard = null;
  let monitorRequest;
  let searchedPlace;
  let placeRequest;
  let searchTimer;
  const searchInput = document.querySelector("#location-search");
  const searchResults = document.querySelector("#location-search-results");
  const searchStatus = document.querySelector("#location-search-status");
  const searchAlerts = document.querySelector("#location-search-alerts");

  function node(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    return element;
  }

  function coordinatesAreValid(latitude, longitude) {
    return latitude !== null
      && latitude !== undefined
      && longitude !== null
      && longitude !== undefined
      && Number.isFinite(Number(latitude))
      && Number.isFinite(Number(longitude))
      && Number(latitude) >= -90
      && Number(latitude) <= 90
      && Number(longitude) >= -180
      && Number(longitude) <= 180;
  }

  function formatCoordinates(latitude, longitude) {
    return `${Number(latitude).toFixed(4)}, ${Number(longitude).toFixed(4)}`;
  }

  function formatEventCoordinates(latitude, longitude) {
    return `${Number(latitude)}, ${Number(longitude)}`;
  }

  function formatDate(value) {
    if (!value) return "Date not provided";
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString();
  }

  function initializeMap() {
    const fallback = document.querySelector("#map-fallback");
    if (!window.L) {
      fallback.replaceChildren(
        node("strong", "", "Map library unavailable"),
        node("span", "", "Check your internet connection and reload to load Leaflet."),
      );
      fallback.classList.add("map-fallback-error");
      return;
    }

    map = L.map("map", {
      zoomControl: false,
      attributionControl: true,
      preferCanvas: true,
      minZoom: 2,
      maxZoom: 19,
      maxBounds: [[-85.05112878, -180], [85.05112878, 180]],
      maxBoundsViscosity: 1,
    }).setView([Number(latitudeInput.value), Number(longitudeInput.value)], 5);

    map.createPane("streetTiles");
    map.getPane("streetTiles").style.zIndex = "200";
    map.createPane("satelliteTiles");
    map.getPane("satelliteTiles").style.zIndex = "201";
    map.createPane("terrainTiles");
    map.getPane("terrainTiles").style.zIndex = "202";

    tiles.street = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      maxNativeZoom: 19,
      pane: "streetTiles",
      attribution: "&copy; <a href=\"https://www.openstreetmap.org/copyright\">OpenStreetMap contributors</a>",
    });
    tiles.satellite = L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
      {
        maxZoom: 19,
        maxNativeZoom: 19,
        pane: "satelliteTiles",
        attribution: "Tiles &copy; Esri — Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community",
      },
    );
    tiles.terrain = L.tileLayer("https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      maxNativeZoom: 17,
      pane: "terrainTiles",
      attribution: "Map data: &copy; OpenStreetMap contributors, SRTM | Map style: &copy; <a href=\"https://opentopomap.org\">OpenTopoMap</a> (CC-BY-SA)",
    });
    for (const layer of Object.values(tiles)) {
      layer.on("tileerror", () => {
        const warning = document.querySelector("#map-tile-warning");
        warning.hidden = false;
        warning.textContent = "Map tiles are unavailable. Check your connection or try another layer.";
      });
      layer.on("tileload", () => {
        document.querySelector("#map-tile-warning").hidden = true;
      });
    }
    tiles.street.addTo(map);
    L.control.layers(
      { Street: tiles.street, Satellite: tiles.satellite, Terrain: tiles.terrain },
      null,
      { position: "topright", collapsed: window.matchMedia("(max-width: 620px)").matches },
    ).addTo(map);
    L.control.zoom({ position: "topright" }).addTo(map);

    markerLayer = L.layerGroup().addTo(map);
    watchCircle = L.circle([Number(latitudeInput.value), Number(longitudeInput.value)], {
      radius: Number(radiusInput.value) * 1000,
      color: "#64d9e7",
      weight: 1.5,
      opacity: 0.8,
      fillColor: "#4ca9e9",
      fillOpacity: 0.08,
      className: "watch-radius",
    }).addTo(map);
    watchMarker = L.marker([Number(latitudeInput.value), Number(longitudeInput.value)], {
      icon: L.divIcon({
        className: "watch-marker-icon",
        html: '<span class="watch-marker-pulse"><span></span></span>',
        iconSize: [24, 24],
        iconAnchor: [12, 12],
      }),
      keyboard: true,
      title: "Selected monitoring center",
      zIndexOffset: 1000,
    }).addTo(map);
    watchMarker.bindTooltip("Selected monitoring center", { direction: "top", offset: [0, -11] });
    document.querySelector("#map-fallback").hidden = true;
    map.on("baselayerchange", (event) => {
      const tileNames = {
        Street: "STREET MAP · OPENSTREETMAP",
        Satellite: "SATELLITE IMAGERY · ESRI",
        Terrain: "TERRAIN · OPENTOPO",
      };
      const maxZoom = event.layer.options.maxNativeZoom;
      map.setMaxZoom(maxZoom);
      if (map.getZoom() > maxZoom) map.setZoom(maxZoom);
      document.querySelector("#map-tile-note").textContent = tileNames[event.name] || `${event.name.toUpperCase()} MAP`;
    });
    map.invalidateSize();
    document.dispatchEvent(new CustomEvent("dg-map-ready", { detail: { map, locateEvent } }));
  }

  function setSelectedEvent(event) {
    selectedEvent = event;
    document.querySelectorAll(".event-marker-container.is-selected").forEach((marker) => marker.classList.remove("is-selected"));
    event.marker?.getElement()?.classList.add("is-selected");
    document.querySelector("#selected-event-name").textContent = event.title || hazardLabels[event.type] || "Disaster event";
    const details = [];
    if (event.type) details.push(hazardLabels[event.type] || event.type);
    if (coordinatesAreValid(event.latitude, event.longitude)) {
      details.push(formatEventCoordinates(event.latitude, event.longitude));
    }
    if (event.date) details.push(formatDate(event.date));
    if (event.severity) details.push(event.severity);
    if (event.source) details.push(event.source);
    document.querySelector("#selected-event-details").textContent =
      details.length ? details.join(" · ") : "No additional event details are available.";
    document.querySelector("#selected-event-panel").classList.toggle("has-event", event.kind === "event");
    document.dispatchEvent(new CustomEvent("dg-event-selected", { detail: event }));
  }

  function buildPopup(event) {
    const popup = node("div", "event-popup");
    popup.append(node("strong", "event-popup-title", event.title || hazardLabels[event.type] || "Disaster event"));
    const fields = [
      ["Type", hazardLabels[event.type] || event.type || "Disaster event"],
      ["Location", coordinatesAreValid(event.latitude, event.longitude)
        ? formatEventCoordinates(event.latitude, event.longitude)
        : "Coordinates unavailable"],
      ["Date", formatDate(event.date)],
      ["Severity", event.severity || "Not provided by source"],
      ["Source", event.source || "Not provided"],
    ];
    for (const [label, value] of fields) {
      const row = node("div", "event-popup-row");
      row.append(node("span", "", `${label}:`), node("strong", "", value));
      popup.append(row);
    }
    return popup;
  }

  function getEventSeverity(alert, earthquake) {
    if (alert?.alert_level) return `${alert.alert_level} alert`;
    if (earthquake?.magnitude != null) return `Magnitude ${earthquake.magnitude}`;
    if (earthquake?.tsunami_flag) return "USGS tsunami flag";
    return null;
  }

  function makeEvents(data) {
    const alerts = Array.isArray(data.alerts) ? data.alerts : [];
    const earthquakes = Array.isArray(data.earthquakes) ? data.earthquakes : [];
    const events = [
      ...alerts.map((alert) => ({
        kind: "event",
        type: alert.type || "unknown",
        title: alert.title || "GDACS event",
        latitude: alert.latitude,
        longitude: alert.longitude,
        date: alert.published,
        severity: getEventSeverity(alert, null),
        source: "GDACS",
        link: alert.link,
        distanceKm: alert.distance_km,
      })),
      ...earthquakes.map((earthquake) => ({
        kind: "event",
        type: "earthquake",
        title: earthquake.title || "USGS earthquake",
        latitude: earthquake.latitude,
        longitude: earthquake.longitude,
        date: earthquake.time,
        severity: getEventSeverity(null, earthquake),
        source: "USGS",
        link: earthquake.url,
        distanceKm: earthquake.distance_km,
        magnitude: earthquake.magnitude,
        tsunamiFlag: earthquake.tsunami_flag,
      })),
    ];
    return events.filter((event) => coordinatesAreValid(event.latitude, event.longitude));
  }

  function markerIcon(type) {
    const color = Object.hasOwn(markerColors, type) ? markerColors[type] : markerColors.unknown;
    return L.divIcon({
      className: "event-marker-container",
      html: `<span class="event-marker" style="--marker-color:${color}"><span>${hazardGlyph(type)}</span></span>`,
      iconSize: [30, 36],
      iconAnchor: [15, 30],
      popupAnchor: [0, -27],
    });
  }

  function renderMapEvents() {
    if (!map || !markerLayer) return;
    map.closePopup();
    markerLayer.clearLayers();
    const visibleEvents = activeHazard
      ? mapEvents.filter((event) => event.type === activeHazard)
      : mapEvents;
    for (const event of visibleEvents) {
      const marker = L.marker([Number(event.latitude), Number(event.longitude)], {
        icon: markerIcon(event.type),
        title: event.title,
        keyboard: true,
        zIndexOffset: 1200,
      });
      marker.bindPopup(buildPopup(event), { maxWidth: 280, minWidth: 210 });
      marker.on("click", () => setSelectedEvent(event));
      marker.addTo(markerLayer);
      event.marker = marker;
      if (selectedEvent === event) marker.getElement()?.classList.add("is-selected");
    }
    const count = document.querySelector("#map-event-count");
    count.textContent = `${mapEvents.length} geolocated event${mapEvents.length === 1 ? "" : "s"}`;
    count.title = mapEvents.length
      ? "Markers are event records with coordinates supplied by USGS or GDACS."
      : "No geolocated events were returned for this monitoring area.";
    document.querySelector("#map-filter-reset").hidden = !activeHazard;
  }

  function updateMapLocation(latitude, longitude, radius, shouldFly = true) {
    if (!map) return;
    const center = [Number(latitude), Number(longitude)];
    watchCircle.setLatLng(center).setRadius(Number(radius) * 1000);
    watchMarker.setLatLng(center);
    const place = searchedPlace?.latitude === center[0] && searchedPlace?.longitude === center[1] ? searchedPlace : null;
    watchMarker.setTooltipContent(node("span", "", place?.name || "Selected monitoring center"));
    if (shouldFly) map.flyTo(center, Math.max(map.getZoom(), 5), { duration: 0.8 });
    document.querySelector("#map-location-label").textContent = place?.name || formatCoordinates(latitude, longitude);
    document.querySelector("#intel-coordinates").textContent = formatCoordinates(latitude, longitude);
    document.querySelector("#area-radius").textContent = `${Number(radius).toLocaleString()} KM`;
    if (!selectedEvent || selectedEvent.kind !== "event") {
      setSelectedEvent({
        kind: "center",
        title: place?.name || "Monitoring center",
        latitude,
        longitude,
        source: "Selected watch area",
      });
    }
  }

  function locateEvent(event) {
    if (!map || !coordinatesAreValid(event.latitude, event.longitude)) return;
    activeHazard = null;
    renderMapEvents();
    map.flyTo([Number(event.latitude), Number(event.longitude)], Math.max(map.getZoom(), 7), { duration: 0.8 });
    const matchingEvent = mapEvents.find((item) =>
      item.source === event.source
      && item.title === event.title
      && Number(item.latitude) === Number(event.latitude)
      && Number(item.longitude) === Number(event.longitude));
    if (matchingEvent?.marker) {
      matchingEvent.marker.openPopup();
      setSelectedEvent(matchingEvent);
    } else if (event.kind === "event") {
      if (map._disasterGuardHistoryMarker) map.removeLayer(map._disasterGuardHistoryMarker);
      map._disasterGuardHistoryMarker = L.marker([event.latitude, event.longitude], {
        icon: markerIcon(event.type),
      }).bindPopup(buildPopup(event)).addTo(map).openPopup();
      event.marker = map._disasterGuardHistoryMarker;
      setSelectedEvent(event);
    }
  }

  window.addEventListener("dg:focus-hazard", (event) => {
    const detail = event.detail || {};
    document.dispatchEvent(new Event("dg-reveal-map"));
    locateEvent({
      latitude: detail.lat,
      longitude: detail.lng,
      title: detail.title,
      source: detail.meta && detail.meta[0],
    });
  });

  function locateHazard(type) {
    if (!map) return;
    activeHazard = type;
    renderMapEvents();
    const matches = mapEvents.filter((event) => event.type === type);
    if (matches.length) {
      const first = matches[0];
      map.flyTo([Number(first.latitude), Number(first.longitude)], Math.max(map.getZoom(), 6), { duration: 0.8 });
      if (first.marker) {
        first.marker.openPopup();
        setSelectedEvent(first);
      }
      return;
    }
    const latitude = Number(latitudeInput.value);
    const longitude = Number(longitudeInput.value);
    map.flyTo([latitude, longitude], Math.max(map.getZoom(), 5), { duration: 0.8 });
    setSelectedEvent({
      kind: "center",
      title: `${hazardLabels[type] || type} · no mapped event`,
      latitude,
      longitude,
      source: "No geolocated event of this type in the current feeds",
    });
  }

  function renderHazards(hazards, generatedAt) {
    currentHazards = Array.isArray(hazards) ? hazards : [];
    hazardGrid.replaceChildren();
    if (!currentHazards.length) {
      hazardGrid.append(node("p", "empty-note grid-empty", "No hazard screening data was returned."));
      return;
    }
    for (const hazard of currentHazards) {
      const article = node("article", `hazard-card${hazard.level === "unknown" ? " is-unavailable" : ""}`);
      article.dataset.hazard = hazard.type;
      const top = node("div", "card-top");
      const name = node("div", "hazard-name");
      const glyph = node("span", `hazard-icon ${hazard.type || "unknown"}`);
      glyph.innerHTML = hazardGlyph(hazard.type);
      name.append(glyph);
      name.append(node("span", "", hazardLabels[hazard.type] || hazard.type || "Hazard"));
      const level = levelLabels[hazard.level] || "Unknown";
      const badge = node("span", "status-badge", level);
      badge.dataset.level = level.toLowerCase();
      top.append(name, badge);
      article.append(top, node("p", "hazard-summary", hazard.summary || "No screening summary was provided."));
      const scale = node("div", "risk-scale");
      scale.dataset.level = badge.dataset.level;
      scale.setAttribute("aria-hidden", "true");
      const count = ["unknown", "low", "watch", "elevated", "high"].indexOf(hazard.level);
      for (let index = 0; index < 4; index += 1) {
        scale.append(node("span", index < count ? "is-filled" : ""));
      }
      article.append(scale, node("time", "hazard-time", `Screening updated ${formatDate(generatedAt)}`));
      if (hazard.precautions?.length) {
        const precautions = node("details", "hazard-precautions");
        const list = node("ul");
        hazard.precautions.forEach((item) => list.append(node("li", "", item)));
        precautions.append(node("summary", "", "Safety precautions"), list);
        if (hazard.guidance_sources) precautions.append(node("p", "", hazard.guidance_sources));
        article.append(precautions);
      }
      if (hazard.evidence?.length) {
        const evidence = node("div", "hazard-evidence");
        for (const item of hazard.evidence) evidence.append(node("span", "", item));
        article.append(evidence);
      }
      const footer = node("div", "hazard-card-footer");
      footer.append(node("span", "hazard-source", hazard.source || "Source unavailable"));
      const viewButton = node("button", "view-on-map", "View details");
      viewButton.type = "button";
      viewButton.addEventListener("click", () => {
        document.querySelector("#map-view").scrollIntoView({ behavior: "smooth", block: "start" });
        locateHazard(hazard.type);
      });
      footer.append(viewButton);
      article.append(footer);
      hazardGrid.append(article);
    }
  }

  function renderSources(sources) {
    const container = document.querySelector("#source-status");
    container.replaceChildren();
    const sourceNames = Object.keys(sources || {});
    for (const name of sourceNames) {
      const status = sources[name];
      container.append(node(
        "span",
        `source-chip${status.available ? "" : " offline"}`,
        `${name} ${status.available ? "live" : "unavailable"}`,
      ));
    }
    const availableCount = sourceNames.filter((name) => sources[name].available).length;
    document.querySelector("#connection-state").textContent = sourceNames.length
      && availableCount === sourceNames.length
      ? "Live sources connected"
      : sourceNames.length
        ? `${availableCount} of ${sourceNames.length} sources connected`
        : "Source status unavailable";
    document.querySelector(".connection-badge").classList.toggle(
      "connection-partial",
      availableCount < sourceNames.length,
    );
  }

  function findEventForReport(report) {
    return mapEvents.find((event) =>
      (report.link && event.link === report.link)
      || (event.source === report.source
        && event.title === report.title
        && Number(event.distanceKm) === Number(report.distance_km)));
  }

  function renderReports(reports) {
    currentReports = Array.isArray(reports) ? reports : [];
    const list = document.querySelector("#reports-list");
    const timeline = document.querySelector("#activity-timeline");
    list.replaceChildren();
    timeline.replaceChildren();
    document.querySelector("#report-count").textContent = String(currentReports.length);
    if (!currentReports.length) {
      list.append(node("p", "empty-note", "No recent geolocated reports were returned for this radius."));
      timeline.append(node("li", "empty-note", "No recent reports in the monitoring area."));
      return;
    }
    const sortedReports = [...currentReports].sort((first, second) =>
      (Date.parse(second.published || "") || 0) - (Date.parse(first.published || "") || 0));
    for (const report of sortedReports.slice(0, 5)) {
      const row = node("li");
      const event = findEventForReport(report);
      const title = node(event ? "button" : "strong", event ? "timeline-event" : "", report.title || "Disaster report");
      if (event) {
        title.type = "button";
        title.onclick = () => {
          document.dispatchEvent(new Event("dg-reveal-map"));
          locateEvent(event);
        };
      }
      row.append(node("span", "report-meta", `${report.source || "Source unavailable"} · ${formatDate(report.published)}`), title);
      timeline.append(row);
    }
    for (const report of sortedReports.slice(0, 7)) {
      const event = findEventForReport(report);
      const row = node("article", "report-row");
      const colorType = report.type === "disaster" ? "unknown" : report.type;
      row.append(node("span", `report-marker ${colorType}`, eventIcons[colorType] || "•"));
      const content = node("div", "report-content");
      const title = report.link ? node("a", "report-title", report.title || "Disaster report") : node("strong", "report-title", report.title || "Disaster report");
      if (report.link) {
        try {
          const url = new URL(report.link);
          const trustedHosts = ["gdacs.org", "usgs.gov"];
          const isTrustedHost = trustedHosts.some(
            (host) => url.hostname === host || url.hostname.endsWith(`.${host}`),
          );
          if (isTrustedHost && ["http:", "https:"].includes(url.protocol)) {
            url.protocol = "https:";
            title.href = url.href;
            title.target = "_blank";
            title.rel = "noopener noreferrer";
          } else {
            title.removeAttribute("href");
          }
        } catch {
          title.removeAttribute("href");
        }
      }
      content.append(title);
      const details = [];
      if (report.source) details.push(report.source);
      if (report.alert_level) details.push(`${report.alert_level} alert`);
      if (report.magnitude != null) details.push(`M${report.magnitude}`);
      if (report.distance_km != null) details.push(`${report.distance_km} km`);
      if (report.published) details.push(formatDate(report.published));
      content.append(node("span", "report-meta", details.join(" · ")));
      row.append(content);
      if (event) {
        const locate = node("button", "report-locate", "Locate");
        locate.type = "button";
        locate.setAttribute("aria-label", `Locate ${report.title || "event"} on map`);
        locate.addEventListener("click", () => locateEvent(event));
        row.append(locate);
      }
      list.append(row);
    }
  }

  function renderWeather(weather) {
    const container = document.querySelector("#weather-details");
    container.replaceChildren();
    if (!weather?.current) {
      container.append(node("p", "empty-note", "Weather observations are unavailable."));
      return;
    }
    const current = weather.current;
    const condition = node("div", "weather-condition");
    condition.append(node("span", "weather-symbol", weatherIcon(current.weather_code, current.is_day)));
    const conditionText = node("div", "weather-condition-text");
    conditionText.append(
      node("strong", "", current.condition || "Current conditions"),
      node("span", "", current.apparent_temperature_c != null
        ? `Feels like ${current.apparent_temperature_c} °C`
        : "Current observation"),
    );
    condition.append(conditionText);
    const temperature = current.temperature_c == null ? "—" : `${current.temperature_c}°`;
    const currentTemperature = node("div", "current-temperature");
    currentTemperature.append(node("strong", "", temperature), node("span", "", "AIR TEMP"));
    condition.append(currentTemperature);
    container.append(condition);
    const stats = [
      ["Humidity", current.relative_humidity_percent, "%"],
      ["Wind", current.wind_speed_kmh, " km/h"],
    ];
    for (const [label, value, unit] of stats) {
      const stat = node("div", "weather-stat");
      stat.append(node("span", "", label), node("strong", "", value == null ? "Unavailable" : `${value}${unit}`));
      container.append(stat);
    }
    if (current.observed_at) container.append(node("span", "weather-observed", `Observed ${formatDate(current.observed_at)}`));
    renderRainfallForecast(current, weather.next_6_hours, weather.next_24_hours);
  }

  function renderRainfallForecast(current, nextSixHours, nextTwentyFourHours) {
    const container = document.querySelector("#rainfall-forecast");
    container.replaceChildren();

    const heading = node("div", "rainfall-heading");
    heading.append(
      node("strong", "", "Rainfall"),
      node("span", "", "OPEN-METEO FORECAST"),
    );
    container.append(heading);

    const totals = node("div", "rainfall-totals");
    const observed = node("div", "rainfall-total");
    observed.append(
      node("span", "", "NOW · OBSERVED"),
      node("strong", "", current.precipitation_mm == null ? "Unavailable" : `${current.precipitation_mm} mm`),
    );
    const forecast = node("div", "rainfall-total");
    forecast.append(
      node("span", "", "NEXT 6 HOURS · FORECAST"),
      node("strong", "", nextSixHours?.precipitation_mm == null ? "Unavailable" : `${nextSixHours.precipitation_mm} mm`),
    );
    totals.append(observed, forecast);
    container.append(totals);

    if (nextSixHours?.max_precipitation_probability_percent != null) {
      const probability = node("p", "rainfall-probability");
      probability.append(
        node("span", "", "Peak hourly rain probability"),
        node("strong", "", `${nextSixHours.max_precipitation_probability_percent}%`),
      );
      container.append(probability);
    }
    if (nextTwentyFourHours?.precipitation_mm != null) {
      const nextDay = node("p", "rainfall-next-day");
      nextDay.append(
        node("span", "", "24-hour forecast total"),
        node("strong", "", `${nextTwentyFourHours.precipitation_mm} mm`),
      );
      container.append(nextDay);
    }

    const hours = Array.isArray(nextSixHours?.hourly) ? nextSixHours.hourly : [];
    if (!hours.length) {
      container.append(node("p", "empty-note", "Hourly rainfall forecast is unavailable."));
      return;
    }
    const chart = node("div", "rainfall-chart");
    const maximum = Math.max(0, ...hours.map((hour) => Number(hour.precipitation_mm) || 0));
    for (const hour of hours) {
      const value = Number(hour.precipitation_mm);
      const barHeight = Number.isFinite(value) && maximum > 0
        ? Math.max(3, (value / maximum) * 24)
        : 3;
      const column = node("div", "rainfall-hour");
      const barArea = node("div", "rainfall-bar-area");
      const bar = node("span", "rainfall-bar");
      bar.style.height = `${barHeight}px`;
      const amount = hour.precipitation_mm == null ? "No rainfall estimate" : `${hour.precipitation_mm} mm`;
      const probability = hour.precipitation_probability_percent == null
        ? "Probability unavailable"
        : `${hour.precipitation_probability_percent}% chance`;
      column.title = `${formatDate(hour.time)} · ${amount} · ${probability}`;
      barArea.append(bar);
      column.append(barArea, node("span", "rainfall-hour-label", formatHour(hour.time)));
      chart.append(column);
    }
    container.append(chart);
  }

  function formatHour(value) {
    if (!value) return "—";
    const date = new Date(value);
    return Number.isNaN(date.getTime())
      ? String(value).slice(-5)
      : date.toLocaleTimeString([], { hour: "2-digit" });
  }

  function weatherIcon(code, isDay) {
    if (code === 0) return isDay ? "☀" : "☾";
    if ([1, 2].includes(code)) return isDay ? "☀" : "☁";
    if (code === 3) return "☁";
    if ([45, 48].includes(code)) return "≋";
    if ([51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82].includes(code)) return "☂";
    if ([71, 73, 75, 77, 85, 86].includes(code)) return "❄";
    if ([95, 96, 99].includes(code)) return "ϟ";
    return "·";
  }

  function renderModelUnavailable() {
    const container = document.querySelector("#model-status-grid");
    container.replaceChildren();
    for (const type of ["flood", "cyclone", "earthquake", "landslide", "wildfire", "tsunami"]) {
      const item = node("div", "model-status-item");
      item.append(
        node("span", `hazard-icon ${type}`, eventIcons[type]),
        node("strong", "", hazardLabels[type]),
        node("span", "model-unavailable", "No live prediction"),
      );
      if (type === "flood") {
        const status = item.lastElementChild;
        status.textContent = "Rainfall screening model";
        const button = node("button", "view-on-map", "Run rainfall screening");
        button.type = "button";
        button.onclick = async () => {
          if (!document.querySelector("#location-form").reportValidity()) return;
          button.disabled = true;
          status.textContent = "Loading rainfall inputs…";
          try {
            const params = new URLSearchParams({
              latitude: document.querySelector("#latitude").value,
              longitude: document.querySelector("#longitude").value,
            });
            const response = await fetch(`/api/predict/flood?${params}`);
            if (!response.ok) throw new Error("Rainfall screening unavailable.");
            const model = await response.json();
            status.textContent = `${model.level === "Medium" ? "Moderate" : model.level} rainfall signal · ${model.as_of} · Open-Meteo and local model. Screening only.`;
          } catch (error) {
            status.textContent = "Rainfall screening unavailable.";
          } finally {
            button.disabled = false;
          }
        };
        item.append(button);
      }
      container.append(item);
    }
  }

  function renderBars(containerId, values, unavailableMessage) {
    const container = document.querySelector(containerId);
    container.replaceChildren();
    const entries = Object.entries(values);
    const maximum = Math.max(0, ...entries.map(([, value]) => value));
    if (!entries.length || maximum === 0) {
      container.append(node("p", "chart-empty", unavailableMessage));
      return;
    }
    for (const [label, value] of entries) {
      const row = node("div", "bar-row");
      const heading = node("div", "bar-label");
      heading.append(node("span", "", label), node("strong", "", String(value)));
      const track = node("div", "bar-track");
      const fill = node("span", "bar-fill");
      fill.style.width = `${Math.max(4, (value / maximum) * 100)}%`;
      track.append(fill);
      row.append(heading, track);
      container.append(row);
    }
  }

  function renderAnalytics() {
    const eventCounts = new Map();
    for (const report of currentReports) {
      const type = report.type && report.type !== "disaster" ? report.type : "Other";
      const label = hazardLabels[type] || type;
      eventCounts.set(label, (eventCounts.get(label) || 0) + 1);
    }
    renderBars(
      "#event-distribution",
      Object.fromEntries([...eventCounts.entries()].sort((first, second) => second[1] - first[1])),
      "No nearby event records are available for this area.",
    );

    const levelCounts = new Map();
    for (const hazard of currentHazards) {
      const label = levelLabels[hazard.level] || "Unavailable";
      levelCounts.set(label, (levelCounts.get(label) || 0) + 1);
    }
    const order = ["Critical", "High", "Moderate", "Low", "Unavailable"];
    const orderedLevels = Object.fromEntries(order
      .filter((level) => levelCounts.has(level))
      .map((level) => [level, levelCounts.get(level)]));
    renderBars(
      "#risk-distribution",
      orderedLevels,
      "Hazard screening levels are unavailable.",
    );
  }

  function updateLocationLabels(latitude, longitude, radius) {
    const coordinates = formatCoordinates(latitude, longitude);
    document.querySelector("#location-label").textContent = coordinates;
    document.querySelector("#map-location-label").textContent = coordinates;
    document.querySelector("#intel-coordinates").textContent = coordinates;
    document.querySelector("#area-radius").textContent = `${Number(radius).toLocaleString()} KM`;
  }

  function showSearchStatus(message) {
    searchStatus.textContent = message;
    searchAlerts.replaceChildren();
    searchAlerts.hidden = true;
    searchResults.hidden = false;
  }

  function renderSearchAlerts(place, data, radius) {
    const feeds = ["USGS", "GDACS"].filter((source) => data.sources?.[source]?.available);
    const events = mapEvents
      .filter((event) => event.distanceKm != null && event.distanceKm <= radius)
      .sort((a, b) => (Date.parse(b.date) || 0) - (Date.parse(a.date) || 0));
    const summary = feeds.length
      ? `${events.length || "No"} recent disaster reports within ${radius} km.`
      : "Live event feeds unavailable. Current disaster activity is unknown.";
    const coverage = feeds.length === 1 ? ` Results from ${feeds[0]} only.` : "";
    showSearchStatus(`${place.name} · ${summary}${coverage}`);
    for (const event of events) {
      const row = node("li");
      const button = node("button", "", event.title);
      button.type = "button";
      button.addEventListener("click", () => {
        window.dispatchEvent(new CustomEvent("dg:focus-hazard", {
          detail: { lat: event.latitude, lng: event.longitude, title: event.title, type: event.type, meta: [event.source, event.severity] },
        }));
        searchResults.hidden = true;
        searchInput.focus();
      });
      const details = [hazardLabels[event.type], event.severity, event.source, formatDate(event.date), `${event.distanceKm} km away`];
      row.append(button, node("small", "", details.filter(Boolean).join(" · ")));
      searchAlerts.append(row);
    }
    searchAlerts.hidden = events.length === 0;
  }

  async function loadMonitor(trigger) {
    const fromSearch = trigger === "search";
    if (monitorRequest && !fromSearch) return;
    const latitude = Number(latitudeInput.value);
    const longitude = Number(longitudeInput.value);
    const radius = Number(radiusInput.value);
    const errorBanner = document.querySelector("#error-banner");
    const updateButton = form.querySelector("button[type=submit]");
    const refreshButton = document.querySelector("#refresh-button");
    if (!coordinatesAreValid(latitude, longitude)) {
      errorBanner.textContent = "Enter a valid latitude and longitude before updating the monitoring area.";
      errorBanner.hidden = false;
      return;
    }
    monitorRequest?.abort();
    const request = new AbortController();
    monitorRequest = request;
    const place = searchedPlace?.latitude === latitude && searchedPlace?.longitude === longitude ? searchedPlace : null;
    updateButton.disabled = true;
    refreshButton.disabled = true;
    refreshButton.classList.add("is-refreshing");
    errorBanner.hidden = true;
    document.querySelector("#connection-state").textContent = "Refreshing live sources";
    try {
      const params = new URLSearchParams({ latitude, longitude, radius_km: radius });
      const response = await fetch(`/api/monitor?${params}`, { signal: request.signal });
      if (!response.ok) {
        throw new Error(`Monitor request failed (${response.status}): ${await response.text()}`);
      }
      const data = await response.json();
      if (request.signal.aborted) return;
      updateLocationLabels(latitude, longitude, radius);
      updateMapLocation(latitude, longitude, radius, !place);
      mapEvents = makeEvents(data);
      renderMapEvents();
      renderHazards(data.hazards, data.generated_at);
      renderSources(data.sources);
      renderReports(data.nearby_reports);
      renderWeather(data.weather);
      if (place && place === searchedPlace && !searchResults.hidden) renderSearchAlerts(place, data, radius);
      document.dispatchEvent(new CustomEvent("dg-monitor-updated", { detail: data }));
      renderAnalytics();
      const sources = Object.values(data.sources || {});
      const online = sources.filter((source) => source.available).length;
      const eventFeedsAvailable = data.sources?.USGS?.available || data.sources?.GDACS?.available;
      document.querySelector("#summary-events").textContent = eventFeedsAvailable ? currentReports.length : "—";
      const signals = data.hazards?.filter((hazard) => hazard.level !== "unknown") ?? [];
      document.querySelector("#summary-risk").textContent = signals.length
        ? signals.filter((hazard) => ["high", "elevated"].includes(hazard.level)).length
        : "—";
      document.querySelector("#summary-feeds").textContent = sources.length ? `${online} of ${sources.length}` : "—";
      const temperature = data.weather?.current?.temperature_c;
      document.querySelector("#summary-weather").textContent = temperature == null ? "—" : `${temperature} °C`;
      document.querySelector(".connection-badge").dataset.state = !online ? "unavailable" : online === sources.length ? "available" : "partial";
      document.querySelector("#updated-at").textContent = `Updated ${new Date(data.generated_at).toLocaleTimeString()}`;
      if (Object.values(data.sources || {}).some((source) => !source.available)) {
        errorBanner.textContent = "Some live feeds are unavailable. Results are partial; refresh or check again later.";
        errorBanner.hidden = false;
      }
    } catch (error) {
      if (request.signal.aborted) return;
      if (place && place === searchedPlace && !searchResults.hidden) {
        showSearchStatus(`${place.name} · Could not load live alerts. Try Locate again.`);
      }
      errorBanner.textContent = error instanceof Error ? error.message : "Unable to load hazard data.";
      errorBanner.hidden = false;
      document.querySelector("#connection-state").textContent = "Update failed";
      document.querySelector(".connection-badge").dataset.state = "unavailable";
    } finally {
      if (monitorRequest === request) {
        monitorRequest = null;
        updateButton.disabled = false;
        refreshButton.disabled = false;
        refreshButton.classList.remove("is-refreshing");
        if (map) window.setTimeout(() => map.invalidateSize(), 100);
      }
    }
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    loadMonitor();
  });

  document.querySelector("#refresh-button").addEventListener("click", loadMonitor);

  async function searchLocation() {
    clearTimeout(searchTimer);
    placeRequest?.abort();
    const query = searchInput.value.trim();
    if (!query) return;
    const request = new AbortController();
    placeRequest = request;
    const match = query.match(/^\s*(-?\d+(?:\.\d+)?)\s*[, ]\s*(-?\d+(?:\.\d+)?)\s*$/);
    showSearchStatus("Finding location…");
    try {
      let place;
      if (match) {
        const [, lat, lon] = match;
        const latitude = Number(lat), longitude = Number(lon);
        if (!coordinatesAreValid(latitude, longitude)) {
          showSearchStatus("Enter latitude between −90 and 90 and longitude between −180 and 180.");
          return;
        }
        place = { name: formatCoordinates(latitude, longitude), latitude, longitude };
      } else {
        if (query.length < 3) {
          showSearchStatus("Enter at least three characters to search by place name.");
          return;
        }
        const params = new URLSearchParams({ q: query });
        const response = await fetch(`/api/places?${params}`, { signal: request.signal });
        if (!response.ok) throw new Error("Place lookup failed");
        ({ place } = await response.json());
        if (request.signal.aborted) return;
        if (!place) {
          showSearchStatus("No matching place found.");
          return;
        }
      }
      searchedPlace = place;
      latitudeInput.value = place.latitude;
      longitudeInput.value = place.longitude;
      activeHazard = null;
      selectedEvent = null;
      mapEvents = [];
      document.dispatchEvent(new Event("dg-reveal-map"));
      renderMapEvents();
      updateMapLocation(place.latitude, place.longitude, radiusInput.value, false);
      map?.flyTo([place.latitude, place.longitude], 5, { duration: 0.8 });
      document.dispatchEvent(new CustomEvent("dg-place-focused", {
        detail: { ...place, radius_km: Number(radiusInput.value) },
      }));
      showSearchStatus(`${place.name} · Loading live alerts…`);
      loadMonitor("search");
    } catch {
      if (!request.signal.aborted) showSearchStatus("Place lookup is unavailable. Try again or search by latitude, longitude.");
    }
  }

  searchInput.addEventListener("input", () => {
    clearTimeout(searchTimer);
    placeRequest?.abort();
    searchedPlace = null;
    searchResults.hidden = true;
    if (searchInput.value.trim().length >= 3) searchTimer = setTimeout(searchLocation, 700);
  });
  document.querySelector("#location-search-form").addEventListener("submit", (event) => {
    event.preventDefault();
    searchLocation();
  });
  document.querySelector("#location-search-form").addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    clearTimeout(searchTimer);
    placeRequest?.abort();
    searchResults.hidden = true;
  });
  document.addEventListener("pointerdown", (event) => {
    if (!event.target.closest("#location-search-form")) searchResults.hidden = true;
  });

  document.querySelector("#use-location").addEventListener("click", () => {
    const errorBanner = document.querySelector("#error-banner");
    if (!navigator.geolocation) {
      errorBanner.textContent = "Geolocation is not supported by this browser.";
      errorBanner.hidden = false;
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (position) => {
        latitudeInput.value = position.coords.latitude.toFixed(5);
        longitudeInput.value = position.coords.longitude.toFixed(5);
        loadMonitor();
      },
      () => {
        errorBanner.textContent = "Could not read your location. Allow location access or enter coordinates.";
        errorBanner.hidden = false;
      },
      { timeout: 10000, maximumAge: 300000 },
    );
  });

  document.querySelector("#map-filter-reset").addEventListener("click", () => {
    activeHazard = null;
    renderMapEvents();
    if (map) map.flyTo([Number(latitudeInput.value), Number(longitudeInput.value)], Math.max(map.getZoom(), 5), { duration: 0.7 });
  });

  initializeMap();
  renderModelUnavailable();
  updateLocationLabels(latitudeInput.value, longitudeInput.value, radiusInput.value);
  loadMonitor();
  window.setInterval(loadMonitor, 5 * 60 * 1000);

  const mapFrame = document.querySelector(".map-frame");
  const fullscreenButton = document.querySelector("#map-fullscreen-button");
  const fullscreenLabel = fullscreenButton.querySelector(".map-fullscreen-label");

  fullscreenButton.addEventListener("click", async () => {
    const errorBanner = document.querySelector("#error-banner");
    errorBanner.hidden = true;
    try {
      if (document.fullscreenElement === mapFrame) {
        await document.exitFullscreen();
      } else {
        await mapFrame.requestFullscreen();
      }
    } catch (error) {
      errorBanner.textContent = error instanceof Error
        ? `Could not change map fullscreen mode: ${error.message}`
        : "Could not change map fullscreen mode.";
      errorBanner.hidden = false;
    }
  });

  document.addEventListener("fullscreenchange", () => {
    const isFullscreen = document.fullscreenElement === mapFrame;
    fullscreenButton.setAttribute("aria-pressed", String(isFullscreen));
    fullscreenButton.setAttribute(
      "aria-label",
      isFullscreen ? "Exit map fullscreen" : "View map fullscreen",
    );
    fullscreenLabel.textContent = isFullscreen ? "Exit full screen" : "Full screen";
    fullscreenButton.classList.toggle("is-fullscreen", isFullscreen);
    if (map) window.setTimeout(() => map.invalidateSize(), 150);
  });
