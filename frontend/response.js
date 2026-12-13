(() => {
  "use strict";
  const $ = (selector) => document.querySelector(selector);
  const categories = ["cyclone", "earthquake", "flood", "wildfire", "landslide", "tsunami"];
  const reviews = ["Pending verification", "Under review", "Verified", "Rejected", "Resolved"];
  let map;
  let locateEvent;
  let resourceLayers;
  let reportLayer;
  let selectedIncident;
  let monitor;
  let weatherLayer;
  let weatherView = { metric: "Off", opacity: "90" };
  let satelliteLayer;
  let revision = 0;
  let mapPick;
  let currentModule;

  const iconPaths = {
    overview: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
    map: "m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3z M9 3v15 M15 6v15",
    shield: "M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11Z M12 8v4 m0 4h.01",
    activity: "M3 12h4l3-8 4 16 3-8h4",
    heart: "M20.8 4.6a5.5 5.5 0 0 0-7.8 0l-1 1-1-1a5.5 5.5 0 0 0-7.8 7.8l8.8 8.8 8.8-8.8a5.5 5.5 0 0 0 0-7.8Z",
    phone: "M22 16.9v3a2 2 0 0 1-2.2 2A18 18 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7l.5 3a2 2 0 0 1-.5 2.1l-1.3 1.3a16 16 0 0 0 6.1 6.1l1.3-1.3a2 2 0 0 1 2.1-.5l3 .5a2 2 0 0 1 1.7 2Z",
    users: "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2 M22 21v-2a4 4 0 0 0-3-3.87 M16 3.13a4 4 0 0 1 0 7.75 M13 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0Z",
    file: "M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z M14 2v6h6 M8 13h8 M8 17h8",
    satellite: "m13 7 4 4 M6 10l-3 3 8 8 3-3 M9 7l4-4 8 8-4 4z M7 17l-4 4",
    chart: "M3 3v18h18 M8 15v2 M13 10v7 M18 6v11",
    history: "M3 12a9 9 0 1 1 2.7 6.4 M3 3v9h9 M12 7v5l3 2",
    pin: "M20 10c0 6-8 11-8 11s-8-5-8-11a8 8 0 1 1 16 0Z M15 10a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z",
    bell: "M18 8a6 6 0 1 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9 M10 21h4",
    chat: "M21 11.5a8.4 8.4 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.4 8.4 0 0 1-3.8-.9L3 21l1.9-5.7a8.4 8.4 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.4 8.4 0 0 1 3.8-.9h.5a8.5 8.5 0 0 1 8 8z",
    settings: "M4 6h16 M4 12h16 M4 18h16 M8 4v4 M16 10v4 M10 16v4",
    layers: "m12 2 10 5-10 5L2 7z M2 12l10 5 10-5 M2 17l10 5 10-5",
    menu: "M4 6h16 M4 12h16 M4 18h16",
    cross: "M9 3h6v6h6v6h-6v6H9v-6H3V9h6z",
    flame: "M12 22c-4 0-7-3-7-7 0-3 2-5 3-6 0 3 3 3 3 0 0-2 1-5 4-7-1 5 4 7 4 13 0 4-3 7-7 7z",
  };

  function icon(name, lucideName) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("class", "ui-icon");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "1.8");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    if (lucideName) svg.dataset.lucide = lucideName;
    const path = document.createElementNS(svg.namespaceURI, "path");
    path.setAttribute("d", iconPaths[name]);
    svg.append(path);
    return svg;
  }

  function element(tag, text, parent) {
    const result = document.createElement(tag);
    if (text != null) result.textContent = text;
    parent?.append(result);
    return result;
  }

  function action(parent, label, handler, variant = "") {
    const button = element("button", label, parent);
    button.type = "button";
    button.className = `button ${variant}`.trim();
    button.onclick = () => run(handler, button);
    return button;
  }

  function link(parent, label, url) {
    const item = element("a", label, parent);
    item.href = url;
    return item;
  }

  function input(parent, label, type = "text") {
    const wrapper = element("label", label, parent);
    wrapper.className = type === "checkbox" ? "check-field" : "form-field";
    const field = element("input", null, wrapper);
    field.type = type;
    return field;
  }

  function select(parent, label, choices) {
    const wrapper = element("label", label, parent);
    wrapper.className = "form-field";
    const field = element("select", null, wrapper);
    choices.forEach((choice) => { element("option", choice || "All", field).value = choice; });
    return field;
  }

  function badge(parent, text) {
    const value = element("span", text, parent);
    value.className = "status-badge";
    value.dataset.level = text.toLowerCase().replaceAll(" ", "-");
    return value;
  }

  function photoPreview(parent, id) {
    const url = `${response}/reports/${id}/photo`;
    const image = element("img", null, link(parent, "", url));
    image.src = url;
    image.alt = "View incident photo";
    image.className = "report-photo";
    image.loading = "lazy";
  }

  function coordinates() {
    const lat = $("#latitude").value;
    const lon = $("#longitude").value;
    if (lat === "" || lon === "" || !$("#latitude").validity.valid || !$("#longitude").validity.valid) {
      throw new Error("Enter valid monitoring coordinates.");
    }
    return { latitude: Number(lat), longitude: Number(lon) };
  }

  async function api(path, method = "GET", body) {
    const response = await fetch(path, {
      method, headers: body ? { "Content-Type": "application/json" } : {},
      body: body ? JSON.stringify(body) : undefined,
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(typeof data.detail === "string" ? data.detail : "Check the submitted fields.");
    }
    return data;
  }

  async function run(handler, button) {
    const status = button?.closest("#impact-analysis")?.querySelector("[role='status']") ?? $("#response-status");
    const currentRevision = revision;
    status.textContent = "Loading…";
    if (button) button.disabled = true;
    try {
      await handler();
      if (currentRevision === revision && status.textContent === "Loading…") status.textContent = "";
    } catch (error) {
      if (currentRevision === revision) status.textContent = navigator.onLine ? error.message : "Offline. Try again when connected.";
    } finally {
      if (button) button.disabled = false;
    }
  }

  function gps() {
    return new Promise((resolve, reject) => {
      if (!navigator.geolocation) return reject(new Error("Location is unavailable on this device."));
      navigator.geolocation.getCurrentPosition(
        ({ coords }) => resolve({ latitude: coords.latitude, longitude: coords.longitude }),
        () => reject(new Error("Location permission was denied or the device could not get a fix.")),
        { timeout: 12000 },
      );
    });
  }

  const intel = "/api/intelligence";
  const response = "/api/response";

  function showResources(panel) {
    const initial = coordinates();
    const controls = element("div", null, panel);
    controls.className = "module-filters resource-controls";
    const lat = input(controls, "Latitude", "number");
    const lon = input(controls, "Longitude", "number");
    lat.value = initial.latitude.toFixed(5);
    lon.value = initial.longitude.toFixed(5);
    lat.step = lon.step = "any";
    const radius = select(controls, "Search radius", ["2 km", "5 km", "10 km", "20 km"]);
    radius.value = "5 km";
    const status = element("p", "", panel);
    status.className = "resource-status";
    status.setAttribute("role", "status");
    const filters = element("fieldset", null, panel);
    filters.className = "module-filters";
    filters.hidden = true;
    const results = element("div", null, panel);
    results.className = "module-grid resource-results";
    const markerStyles = {
      Hospital: ["cross", "#f87171"],
      Clinic: ["cross", "#f9a8d4"],
      "Police station": ["shield", "#60a5fa"],
      "Fire station": ["flame", "#fb923c"],
      "Ambulance station": ["activity", "#c084fc"],
      "Mapped emergency shelter": ["map", "#4ade80"],
    };
    let request;
    let selectedMarker;

    function focusMarker(marker) {
      if (!map || !marker) return;
      goToMap(() => {
        selectedMarker?.getElement()?.classList.remove("is-selected");
        selectedMarker = marker;
        map.setView(marker.getLatLng(), Math.max(15, map.getZoom()));
        marker.getElement()?.classList.add("is-selected");
        marker.openPopup();
      });
    }

    async function load() {
      const point = { latitude: Number(lat.value), longitude: Number(lon.value) };
      const km = Number.parseInt(radius.value, 10);
      if (!lat.value || !lon.value || Math.abs(point.latitude) > 90 || Math.abs(point.longitude) > 180) {
        status.className = "resource-status is-error";
        status.textContent = "Enter valid latitude and longitude coordinates.";
        return;
      }
      const params = new URLSearchParams({ ...point, radius: km });
      const key = params.toString();
      if (request?.key === key) return;
      const token = { key };
      request = token;
      status.className = "resource-status is-loading";
      status.textContent = "Searching OpenStreetMap for nearby facilities?";
      filters.hidden = true;
      results.replaceChildren();
      resourceLayers?.remove();
      resourceLayers = null;
      selectedMarker = null;

      try {
        const data = await api(`${intel}/resources?${params}`);
        if (request !== token || !panel.isConnected) return;
        const timestamp = new Date(data.fetched_at).toLocaleString();
        status.className = "resource-status";
        const message = data.stale ? "Providers unavailable. Showing previously cached results."
          : data.cached ? "Showing cached results." : "OpenStreetMap results received.";
        status.textContent = `${message} Last retrieved ${timestamp}.`;
        if (!data.items.length) {
          element("p", `No matching OpenStreetMap facilities were returned within ${km} km.`, results);
          return;
        }
        resourceLayers = map ? L.layerGroup().addTo(map) : null;
        filters.replaceChildren();
        element("legend", "Resource categories", filters);
        filters.hidden = false;
        const groups = new Map();
        for (const category of new Set(data.items.map((item) => item.category))) {
          const filter = element("label", null, filters);
          filter.className = "check-field";
          const toggle = element("input", null, filter);
          toggle.type = "checkbox";
          toggle.checked = true;
          filter.append(category);
          const layer = resourceLayers ? L.layerGroup().addTo(resourceLayers) : null;
          const cards = [];
          groups.set(category, { layer, cards });
          toggle.onchange = () => {
            cards.forEach((card) => { card.hidden = !toggle.checked; });
            if (layer && toggle.checked) resourceLayers.addLayer(layer);
            else if (layer) resourceLayers.removeLayer(layer);
          };
        }
        for (const item of data.items) {
          const { layer, cards } = groups.get(item.category);
          const [glyph, color] = markerStyles[item.category] ?? ["pin", "#94a3b8"];
          let marker;
          const details = (container) => {
            const heading = element("h3", null, container);
            heading.style.color = color;
            heading.append(icon(glyph), item.name);
            element("p", `${item.category} ? ${item.distance_km} km away`, container);
            element("p", item.address || "Address unavailable", container);
            element("p", item.phone || "Phone unavailable", container);
            link(container, "OpenStreetMap source", item.url);
            const route = `${point.latitude},${point.longitude};${item.latitude},${item.longitude}`;
            link(container, "Get Directions", `https://www.openstreetmap.org/directions?engine=fossgis_osrm_car&route=${encodeURIComponent(route)}`).className = "button";
          };
          const card = element("article", null, results);
          cards.push(card);
          details(card);
          if (layer) {
            const popup = element("div");
            details(popup);
            element("p", data.limitation, popup);
            const glyphNode = icon(glyph);
            glyphNode.style.color = color;
            marker = L.marker([item.latitude, item.longitude], {
              title: item.name,
              icon: L.divIcon({ className: "resource-marker", html: glyphNode,
                iconSize: [28, 28], iconAnchor: [14, 14], popupAnchor: [0, -14] }),
            }).bindPopup(popup).addTo(layer);
            marker.on("click", () => {
              selectedMarker?.getElement()?.classList.remove("is-selected");
              selectedMarker = marker;
              marker.getElement()?.classList.add("is-selected");
            });
            action(card, "View on Map", () => focusMarker(marker), "button-primary");
          }
        }
      } catch (error) {
        if (request !== token || !panel.isConnected) return;
        status.className = "resource-status is-error";
        status.textContent = navigator.onLine ? error.message : "Offline. Reconnect and refresh the lookup.";
      } finally {
        if (request === token) request = null;
      }
    }

    action(controls, "Refresh resources", load, "button-primary");
    action(controls, "Pick centre on map", () => {
      if (!map) throw new Error("The map is unavailable.");
      beginMapPick("#resources", "Select the centre of the emergency resource search.", ({ lat: latitude, lng: longitude }) => {
        lat.value = latitude.toFixed(5);
        lon.value = longitude.toFixed(5);
        return load();
      });
    });
    radius.onchange = load;
    element("p", "Listings come from OpenStreetMap. Verify shelter designation, facility availability and route safety with local authorities.", panel);
    link(panel, "OpenStreetMap data license (ODbL)", "https://www.openstreetmap.org/copyright");
    return load();
  }

  function history(panel, timelineOnly = false) {
    const filters = element("div", null, panel);
    filters.className = "module-filters";
    const category = select(filters, "Category", ["", "earthquake", "cyclone"]);
    const search = input(filters, "Search places and names", "search");
    const from = input(filters, "From", "date");
    const to = input(filters, "To", "date");
    const local = input(filters, "Within monitoring radius", "checkbox");
    const results = element("div", null, panel);
    const load = async (offset = 0) => {
      const params = new URLSearchParams({ category: category.value, search: search.value, offset });
      if (from.value) params.set("start", from.value);
      if (to.value) params.set("end", to.value);
      if (local.checked) {
        Object.entries(coordinates()).forEach(([key, value]) => params.set(key, value));
        params.set("radius", $("#radius").value);
      }
      const data = await api(`${intel}/history?${params}`);
      results.replaceChildren();
      element("p", data.coverage, results);
      element("p", `${data.total} historical records`, results);
      if (!timelineOnly) {
        const chart = select(results, "Chart", ["Category", "Year", "Month", "Magnitude bins"]);
        const bars = element("div", null, results);
        bars.className = "history-chart";
        const renderBars = () => {
          const dataset = { Category: data.categories, Year: data.years, Month: data.months, "Magnitude bins": data.magnitudes };
          const values = Object.entries(dataset[chart.value]).sort();
          bars.replaceChildren();
          const maximum = Math.max(1, ...values.map(([, count]) => count));
          for (const [label, count] of values) {
            const row = element("label", `${label} · ${count}`, bars);
            const bar = element("meter", null, row);
            bar.max = maximum;
            bar.value = count;
            bar.setAttribute("aria-label", `${label}: ${count} events`);
          }
        };
        chart.onchange = renderBars;
        renderBars();
      }
      const timeline = element("div", null, results);
      timeline.className = "history-timeline";
      for (const item of data.items) {
        const row = element("article", null, timeline);
        element("time", item.date.slice(0, 10), row).dateTime = item.date;
        element("strong", item.title, row);
        element("span", item.severity || item.type, row);
        action(row, "View on map", () => {
          if (!locateEvent) throw new Error("The map is unavailable.");
          goToMap(() => locateEvent({ ...item, kind: "event" }));
        });
      }
      if (offset) action(results, "Previous 50", () => load(offset - 50));
      if (offset + 50 < data.total) action(results, "Next 50", () => load(offset + 50));
    };
    action(filters, "Apply filters", () => load(), "button-primary");
    return load();
  }

  async function community(panel) {
    const category = select(panel, "Category", categories);
    const title = input(panel, "Incident title");
    const descriptionLabel = element("label", "Description", panel);
    descriptionLabel.className = "form-field full-field";
    const description = element("textarea", null, descriptionLabel);
    description.rows = 4;
    const date = input(panel, "Local incident date and time", "datetime-local");
    const location = element("p", null, panel);
    let point;
    function setPoint(value) {
      point = value;
      location.textContent = `${point.latitude.toFixed(4)}, ${point.longitude.toFixed(4)}`;
    }
    setPoint(coordinates());
    action(panel, "Pick location on map", () => {
      if (!map) throw new Error("The map is unavailable.");
      beginMapPick("#community", "Select a point on the map for your report.", (latlng) => {
        setPoint({ latitude: latlng.lat, longitude: latlng.lng });
      });
    });
    action(panel, "Use device location", async () => setPoint(await gps()));
    action(panel, "Submit report", async () => {
      if (!date.value) throw new Error("Enter the incident date and time.");
      await api(`${response}/reports`, "POST", {
        ...point, category: category.value, title: title.value, description: description.value,
        occurred: new Date(date.value).toISOString(),
      });
      openModule("Community Reports");
    }, "button-primary");
    element("p", "Verified reports publish the incident coordinates and description. Leave personal contact details out of the report.", panel);
    const data = await api(`${response}/reports`);
    if (!panel.isConnected) return;
    if (map) {
      reportLayer?.remove();
      reportLayer = L.layerGroup().addTo(map);
      data.items.forEach((report) => {
        const popup = element("div", `Community report · ${report.status} · ${report.title}`);
        element("p", report.description, popup);
        if (report.has_photo) link(popup, "View report photo", `${response}/reports/${report.id}/photo`);
        L.circleMarker([report.latitude, report.longitude], {
          color: "#c997ff", fillOpacity: 0.75, radius: 8, dashArray: "3 2",
        }).bindPopup(popup).addTo(reportLayer);
      });
    }
    element("h3", "My reports", panel);
    if (!data.own.length) element("p", "No reports submitted.", panel);
    for (const report of data.own) {
      const row = element("article", null, panel);
      element("h4", report.title, row);
      badge(row, report.status);
      if (report.has_photo) photoPreview(row, report.id);
      if (report.status === "Pending verification") {
        const upload = input(row, "Optional incident photo", "file");
        upload.accept = "image/png,image/jpeg,image/webp";
        action(row, "Attach photo", async () => {
          const file = upload.files[0];
          if (!file || file.size > 5_000_000) throw new Error("Select an image up to 5 MB.");
          if (!window.confirm("Attach this image for review? Verified reports can display the image to other signed-in users.")) return;
          const result = await fetch(`${response}/reports/${report.id}/photo`, {
            method: "PUT", headers: { "Content-Type": file.type }, body: file,
          });
          if (!result.ok) throw new Error((await result.json()).detail);
          openModule("Community Reports");
        });
      }
    }
    if (data.queue.length) element("h3", "Verification queue", panel);
    for (const report of data.queue) {
      const review = element("article", null, panel);
      element("strong", report.title, review);
      element("p", report.description, review);
      element("p", `${report.category} · ${report.occurred} · ${report.latitude}, ${report.longitude}`, review);
      if (report.has_photo) photoPreview(review, report.id);
      const status = select(review, "Status", reviews);
      status.value = report.status;
      action(review, "Save status", async () => {
        await api(`${response}/reports/${report.id}`, "PATCH", { status: status.value });
        openModule("Community Reports");
      });
    }
  }

  async function watchlist(panel) {
    const name = input(panel, "Location name");
    const minimum = select(panel, "Minimum notification severity", ["High", "Critical", "Moderate"]);
    action(panel, "Save current monitoring location", async () => {
      await api(`${response}/watchlist`, "POST", {
        ...coordinates(), name: name.value, minimum_severity: minimum.value,
      });
      openModule("Location Watchlist");
    });
    const items = await api(`${response}/watchlist`);
    if (!items.length) element("p", "No saved locations.", panel);
    for (const item of items) {
      const row = element("article", null, panel);
      element("strong", `${item.name} · ${item.latitude}, ${item.longitude}`, row);
      action(row, "Get latest conditions", async () => {
        const params = new URLSearchParams({ latitude: item.latitude, longitude: item.longitude, radius_km: 100 });
        const data = await api(`/api/monitor?${params}`);
        const weather = data.weather?.current;
        let output = row.querySelector(".watch-conditions");
        if (!output) {
          output = element("section", null, row);
          output.className = "watch-conditions";
        }
        output.replaceChildren();
        element("p", weather ? `${weather.condition} · ${weather.temperature_c ?? "Unavailable"} °C · Open-Meteo` : "Weather unavailable", output);
        element("p", `Updated ${new Date(data.generated_at).toLocaleString()}`, output);
        data.hazards.forEach((hazard) => element("p", `${hazard.type} · ${hazard.summary}`, output));
        data.nearby_reports.forEach((event) => element("p", `${event.source} · ${event.title}`, output));
      });
      action(row, "Monitor on map", () => {
        $("#latitude").value = item.latitude;
        $("#longitude").value = item.longitude;
        $("#location-form").requestSubmit();
        goToMap();
      });
      action(row, "Remove", async () => {
        await api(`${response}/watchlist/${item.id}`, "DELETE");
        openModule("Location Watchlist");
      });
    }
  }

  async function notifications(panel) {
    element("p", "DisasterGuard updates from GDACS reports within 100 km of saved locations. Refresh to check the recent feed.", panel);
    const severity = select(panel, "Severity", ["", "Moderate", "High", "Critical"]);
    const results = element("div", null, panel);
    const render = async () => {
      const entries = await api(`${response}/notifications`);
      results.replaceChildren();
      const filtered = entries.filter((item) => !severity.value || item.severity === severity.value);
      if (!filtered.length) element("p", "No matching notifications.", results);
      for (const item of filtered) {
        const row = element("article", null, results);
        row.classList.toggle("notification-unread", !item.read);
        badge(row, item.severity);
        element("h4", item.title, row);
        element("p", `${item.read ? "Read" : "Unread"} · GDACS · ${item.location}`, row);
        if (item.url?.startsWith("https://")) link(row, "GDACS source", item.url);
        if (!item.read) action(row, "Mark read", async () => {
          await api(`${response}/notifications/${item.id}`, "PATCH");
          await render();
        });
      }
    };
    if ("Notification" in window) {
      action(panel, "Enable browser notifications", async () => {
        $("#response-status").textContent = `Browser notification permission: ${await Notification.requestPermission()}.`;
      });
    }
    action(panel, "Refresh GDACS notifications", async () => {
      const { added } = await api(`${response}/notifications/refresh`, "POST");
      await render();
      if (added && "Notification" in window && Notification.permission === "granted") {
        try {
          new Notification("DisasterGuard AI", { body: `${added} new GDACS watchlist updates.` });
        } catch {
          $("#response-status").textContent = "New updates are available in the notification list.";
        }
      }
    });
    severity.onchange = () => run(render);
    await render();
  }

  async function family(panel) {
    action(panel, "Create private invitation", async () => {
      const result = await api(`${response}/family/invite`, "POST");
      element("p", `Share this single-use code privately. Expires in 24 hours. ${result.token}`, panel);
    });
    const token = input(panel, "Invitation code");
    action(panel, "Accept invitation", async () => {
      await api(`${response}/family/accept`, "POST", { token: token.value.trim() });
      openModule("Family Safety");
    });
    const status = select(panel, "Safety status", ["Safe", "Need Assistance", "Unknown"]);
    const share = input(panel, "Include one current GPS fix for one hour", "checkbox");
    action(panel, "Share with linked members", async () => {
      if (!window.confirm("Share this check-in with linked members?")) return;
      const location = share.checked ? await gps() : null;
      await api(`${response}/family/check-in`, "POST", { status: status.value, location });
      $("#response-status").textContent = "Check-in shared.";
    });
    const members = await api(`${response}/family`);
    for (const member of members) {
      const row = element("article", null, panel);
      element("h4", member.name, row);
      badge(row, member.status);
      element("p", member.updated ? new Date(member.updated * 1000).toLocaleString() : "No check-in", row);
      if (member.latitude != null) link(row, "Shared location", `https://www.openstreetmap.org/?mlat=${member.latitude}&mlon=${member.longitude}#map=15/${member.latitude}/${member.longitude}`);
      action(row, "Unlink", async () => {
        await api(`${response}/family/${encodeURIComponent(member.name)}`, "DELETE");
        openModule("Family Safety");
      });
    }
  }

  async function sos(panel) {
    action(panel, "Call India emergency services (112)", () => {
      if (window.confirm("Open your phone app to call India’s emergency number 112?")) window.location.href = "tel:112";
    }, "button-danger");
    link(panel, "Ministry of Home Affairs emergency service information", "https://www.mha.gov.in/emergency-response-support-system-erss");
    const name = input(panel, "Trusted contact name");
    const phone = input(panel, "Trusted contact phone", "tel");
    const include = input(panel, "Include my current location", "checkbox");
    const validate = () => {
      if (!/^\+?[\d ()-]{5,25}$/.test(phone.value) || phone.value.replace(/\D/g, "").length < 5) {
        throw new Error("Enter a valid trusted contact phone number.");
      }
      return phone.value.replace(/[^+\d]/g, "");
    };
    action(panel, "Save trusted contact", async () => {
      await api(`${response}/sos/contacts`, "POST", { name: name.value.trim(), phone: validate() });
      openModule("Emergency SOS");
    }, "button-primary");
    action(panel, "Prepare SOS", async () => {
      const recipient = validate();
      if (!window.confirm("Prepare a message for this contact with the selected location-sharing preference?")) return;
      const point = include.checked ? await gps() : null;
      const message = "I need assistance. Please contact me." + (point
        ? ` My coordinates: ${point.latitude.toFixed(5)}, ${point.longitude.toFixed(5)}.` : "");
      const output = element("article", null, panel);
      element("p", message, output);
      link(output, "Open messaging app", `sms:${recipient}?body=${encodeURIComponent(message)}`);
      link(output, "Call trusted contact", `tel:${recipient}`);
    });
    const contacts = await api(`${response}/sos/contacts`);
    for (const contact of contacts) {
      const row = element("article", null, panel);
      element("p", contact.name, row);
      action(row, "Use contact", () => {
        name.value = contact.name;
        phone.value = contact.phone;
      });
      action(row, "Remove", async () => {
        await api(`${response}/sos/contacts/${contact.id}`, "DELETE");
        openModule("Emergency SOS");
      });
    }
  }

  function satellite(panel) {
    element("p", "Experimental comparison for aligned before and after RGB images. Highlighted pixels show visible change from any cause. Flood and burn extent require validated imagery and classification.", panel);
    const before = input(panel, "Before image", "file");
    const after = input(panel, "After image", "file");
    before.accept = after.accept = "image/png,image/jpeg,image/webp";
    const slider = input(panel, "Before/after split", "range");
    const mask = input(panel, "Highlight visible change", "checkbox");
    const canvas = element("canvas", null, panel);
    canvas.hidden = true;
    canvas.setAttribute("aria-label", "Before and after imagery comparison");
    const georeference = element("details", null, panel);
    element("summary", "Map overlay using known image bounds", georeference);
    element("p", "Use north-up Web Mercator images and enter the WGS84 corner coordinates supplied with the export.", georeference);
    const bounds = ["South latitude", "West longitude", "North latitude", "East longitude"].map(
      (label) => input(georeference, label, "number"),
    );
    bounds.forEach((field) => { field.step = "any"; });
    let changeImage;
    action(georeference, "Add change overlay to map", () => {
      if (!map || !changeImage) throw new Error("Compare images first and ensure the map is available.");
      const [south, west, north, east] = bounds.map((field) => Number(field.value));
      if (bounds.some((field) => field.value === "") || south < -85 || north > 85 ||
          west < -180 || east > 180 || south >= north || west >= east) {
        throw new Error("Enter valid southwest and northeast bounds without crossing the antimeridian.");
      }
      satelliteLayer?.remove();
      const extent = [[south, west], [north, east]];
      satelliteLayer = L.imageOverlay(changeImage, extent, {
        opacity: 0.65, alt: "Experimental visible-change overlay",
      }).addTo(map);
      goToMap(() => map.fitBounds(extent, { maxZoom: 15 }));
    }, "button-primary");
    action(georeference, "Remove change overlay", () => satelliteLayer?.remove());
    action(panel, "Compare images", async () => {
      changeImage = null;
      const files = [before.files[0], after.files[0]];
      if (files.some((file) => !file || file.size > 15_000_000 || !/^image\/(png|jpeg|webp)$/.test(file.type))) {
        throw new Error("Choose two PNG, JPEG or WebP images up to 15 MB each.");
      }
      const images = [];
      try {
        for (const file of files) images.push(await createImageBitmap(file));
        if (images[0].width !== images[1].width || images[0].height !== images[1].height) {
          throw new Error("Use co-registered images with matching pixel dimensions.");
        }
        const scale = Math.min(1, 1200 / Math.max(images[0].width, images[0].height));
        canvas.width = Math.max(1, Math.round(images[0].width * scale));
        canvas.height = Math.max(1, Math.round(images[0].height * scale));
        const ctx = canvas.getContext("2d", { willReadFrequently: true });
        const layers = images.map((image) => {
          ctx.drawImage(image, 0, 0, canvas.width, canvas.height);
          return ctx.getImageData(0, 0, canvas.width, canvas.height);
        });
        const changed = new ImageData(new Uint8ClampedArray(layers[1].data), canvas.width, canvas.height);
        for (let index = 0; index < changed.data.length; index += 4) {
          const difference = [0, 1, 2].reduce((sum, channel) =>
            sum + Math.abs(layers[0].data[index + channel] - layers[1].data[index + channel]), 0);
          if (difference > 105) changed.data.set([255, 149, 51, 255], index);
          else changed.data[index + 3] = 0;
        }
        const maskCanvas = document.createElement("canvas");
        maskCanvas.width = canvas.width;
        maskCanvas.height = canvas.height;
        maskCanvas.getContext("2d").putImageData(changed, 0, 0);
        changeImage = maskCanvas.toDataURL("image/png");
        const draw = () => {
          const split = Math.round(canvas.width * Number(slider.value) / 100);
          ctx.putImageData(layers[1], 0, 0);
          if (mask.checked) {
            ctx.save();
            ctx.beginPath();
            ctx.rect(split, 0, canvas.width - split, canvas.height);
            ctx.clip();
            ctx.drawImage(maskCanvas, 0, 0);
            ctx.restore();
          }
          ctx.putImageData(layers[0], 0, 0, 0, 0, split, canvas.height);
        };
        slider.oninput = mask.onchange = draw;
        canvas.hidden = false;
        draw();
      } finally {
        images.forEach((image) => image.close());
      }
    });
  }

  function weatherLayers(panel) {
    element("p", "Open-Meteo model conditions at the selected monitoring point. The marker represents one point in time. Street, satellite and terrain remain available in the map control.", panel);
    const field = select(panel, "Weather marker", ["Off", "Rainfall", "Wind", "Temperature", "Cloud cover"]);
    field.value = weatherView.metric;
    const opacity = input(panel, "Marker opacity", "range");
    opacity.min = "15";
    opacity.value = weatherView.opacity;
    const status = element("p", null, panel);
    const update = () => {
      weatherView = { metric: field.value, opacity: opacity.value };
      weatherLayer?.remove();
      status.textContent = "";
      if (field.value === "Off") return;
      const current = monitor?.weather?.current;
      const point = monitor?.location;
      if (!map || !current || !point) {
        status.textContent = "Point weather data is unavailable.";
        return;
      }
      const data = {
        Rainfall: [current.precipitation_mm, "mm"],
        Wind: [current.wind_speed_kmh, `km/h · direction ${current.wind_direction_degrees ?? "Unavailable"}°`],
        Temperature: [current.temperature_c, "°C"],
        "Cloud cover": [current.cloud_cover_percent, "%"],
      };
      const [value, unit] = data[field.value];
      if (value == null) {
        status.textContent = "Selected observation is unavailable.";
        return;
      }
      const label = `${field.value} · ${value} ${unit} · ${current.observed_at ?? "Time unavailable"} ${monitor.weather.timezone ?? ""}`;
      status.textContent = label;
      weatherLayer = L.circleMarker([point.latitude, point.longitude], {
        radius: 14, color: "#70bdff", fillOpacity: Number(opacity.value) / 100,
      }).bindTooltip(element("span", label), { permanent: true }).addTo(map);
    };
    field.onchange = opacity.oninput = update;
    action(panel, "Show weather on map", () => goToMap(), "button-primary");
    update();
    document.addEventListener("dg-monitor-updated", () => {
      if (panel.isConnected) update();
    }, { signal: moduleEvents.signal });
  }

  let moduleEvents = new AbortController();
  const modules = {
    "Emergency Resources": showResources,
    "Satellite Analysis": satellite,
    "Community Reports": community,
    "Disaster Analytics": history,
    "Historical Events": (panel) => history(panel, true),
    "Location Watchlist": watchlist,
    "Notifications": notifications,
    "Weather Map Layers": weatherLayers,
    "Family Safety": family,
    "Emergency SOS": sos,
  };

  function openModule(name) {
    currentModule = name;
    revision += 1;
    moduleEvents.abort();
    moduleEvents = new AbortController();
    $("#response-title").textContent = name;
    const wrapper = element("div");
    wrapper.className = "module-body";
    $("#response-content").replaceChildren(wrapper);
    return run(() => modules[name](wrapper));
  }

  function goToMap(callback) {
    if (location.hash !== "#map-view") {
      window.history.pushState(null, "", "#map-view");
    }
    renderRoute();
    map?.invalidateSize();
    callback?.();
  }

  function beginMapPick(route, message, callback) {
    mapPick = { route, callback };
    $("#map-pick-message").textContent = message;
    goToMap();
  }

  function finishMapPick(point) {
    if (!mapPick) return;
    const { route, callback } = mapPick;
    mapPick = null;
    window.history.pushState(null, "", route);
    renderRoute(true);
    if (point) callback(point);
  }

  document.addEventListener("dg-map-ready", ({ detail }) => {
    ({ map, locateEvent } = detail);
    map.on("click", ({ latlng }) => finishMapPick(latlng));
  });
  document.addEventListener("dg-monitor-updated", ({ detail }) => {
    monitor = detail;
    weatherLayer?.remove();
  });
  document.addEventListener("dg-event-selected", async ({ detail: event }) => {
    selectedIncident = event;
    document.dispatchEvent(new CustomEvent("dg-incident-summary", { detail: null }));
    const panel = $("#impact-analysis");
    panel.replaceChildren();
    if (event.kind !== "event") return;
    element("h3", "Impact analysis", panel);
    const state = element("p", "Loading incident summary…", panel);
    try {
      const { title, type, source, latitude, longitude, date, severity } = event;
      const result = await api(`${intel}/incident-summary`, "POST", {
        title, type, source, latitude, longitude, date, severity,
      });
      if (selectedIncident !== event) return;
      document.dispatchEvent(new CustomEvent("dg-incident-summary", { detail: result }));
      state.textContent = result.summary;
      element("p", "", panel).setAttribute("role", "status");
      const stats = element("dl", null, panel);
      stats.className = "impact-stats";
      for (const [label, value] of [
        ["Reported severity", event.severity],
        ["Affected area", result.affected_area],
        ["Potentially exposed", result.exposed_population],
        ["Confirmed affected", result.confirmed_affected_population],
      ]) {
        const stat = element("div", null, stats);
        element("dt", label, stat);
        element("dd", value ?? "Unavailable", stat);
      }
      if (result.risks) element("p", result.risks, panel);
      const list = element("ul", null, panel);
      result.precautions.forEach((item) => element("li", item, list));
      if (result.guidance_sources) element("p", result.guidance_sources, panel);
      if (typeof event.link === "string" && /^https:\/\//.test(event.link)) link(panel, "Event source", event.link);
      element("p", `${result.method} Updated ${new Date(result.updated_at).toLocaleString()}.`, panel);
      action(panel, "Check nearby hospitals and current weather", async () => {
        const point = { latitude: event.latitude, longitude: event.longitude };
        const params = new URLSearchParams(point);
        const results = await Promise.allSettled([
          api(`${intel}/resources?${params}&radius=10`),
          api(`/api/monitor?${params}&radius_km=25`),
        ]);
        if (selectedIncident !== event) return;
        let output = panel.querySelector(".impact-context");
        if (!output) {
          output = element("div", null, panel);
          output.className = "impact-context";
        }
        output.replaceChildren();
        const weather = results[1].value?.weather?.current;
        element("p", weather
          ? `Current Open-Meteo conditions at event coordinates · ${weather.condition} · ${weather.temperature_c ?? "Temperature unavailable"} · ${weather.observed_at ?? "Time unavailable"}`
          : "Current weather unavailable.", output);
        const facilities = results[0].value?.items;
        const hospitals = facilities?.filter((item) => item.category === "Hospital");
        element("p", hospitals?.length ? "Mapped hospitals within 10 km (availability unverified)" :
          facilities ? "No hospitals returned within 10 km." : "Hospital lookup unavailable.", output);
        hospitals?.slice(0, 8).forEach((item) => {
          link(element("p", null, output), `${item.name} · ${item.distance_km} km`, item.url);
        });
        element("p", "Verified shelter and infrastructure impact information unavailable.", output);
      });
      action(panel, "Download incident report", () => {
        const report = [result.summary, result.risks, ...result.precautions, result.guidance_sources,
          event.link || "", `Updated: ${result.updated_at}`, result.method].join("\n\n");
        const url = URL.createObjectURL(new Blob([report], { type: "text/plain;charset=utf-8" }));
        const download = document.createElement("a");
        download.href = url;
        download.download = "disasterguard-incident.txt";
        download.click();
        window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      });
    } catch (error) {
      if (selectedIncident === event) state.textContent = error.message;
    }
  });
  const navigation = [
    ["Monitoring", [
      ["top", "Overview", "overview", "layout-dashboard"],
      ["map-view", "Live Disaster Map", "map", "map"],
      ["hazards", "Risk Assessment", "shield", "shield-alert"],
      ["selected-event-panel", "Impact Analysis", "activity", "activity"],
      ["alerts", "Live Alerts", "bell", "bell-ring"],
      ["weather", "Weather Overview", "layers", "cloud-sun"],
    ]],
    ["Emergency response", [
      ["resources", "Emergency Resources", "heart", "heart-pulse"],
      ["sos", "Emergency SOS", "phone", "phone-call"],
      ["family", "Family Safety", "users", "users"],
      ["community", "Community Reports", "file", "file-text"],
    ]],
    ["Intelligence", [
      ["satellite", "Satellite Analysis", "satellite", "satellite"],
      ["disaster-analytics", "Disaster Analytics", "chart", "chart-column"],
      ["history", "Historical Events", "history", "history"],
      ["weather-layers", "Weather Map Layers", "layers", "layers"],
    ]],
    ["Personal tools", [
      ["watchlist", "Location Watchlist", "pin", "map-pin"],
      ["notifications", "Notifications", "bell", "bell"],
      ["assistant", "AI Safety Assistant", "chat", "message-circle"],
      ["settings", "Settings", "settings", "settings-2"],
    ]],
  ];
  const mobile = matchMedia("(max-width: 900px)");
  let collapsed = false;
  let drawerOpen = false;

  function updateNavigation() {
    const sidebar = $("#dashboard-sidebar");
    const toggle = $("#module-toggle");
    const showDrawer = mobile.matches && drawerOpen;
    document.body.classList.toggle("sidebar-collapsed", !mobile.matches && collapsed);
    document.body.classList.toggle("drawer-open", showDrawer);
    $("#drawer-backdrop").hidden = !showDrawer;
    sidebar.inert = mobile.matches && !showDrawer;
    $(".main-content").inert = showDrawer;
    toggle.setAttribute("aria-expanded", String(mobile.matches ? showDrawer : !collapsed));
    toggle.setAttribute("aria-label", mobile.matches ? "Open navigation" : (collapsed ? "Expand navigation" : "Collapse navigation"));
  }

  function closeDrawer(restoreFocus = false) {
    drawerOpen = false;
    updateNavigation();
    if (restoreFocus) $("#module-toggle").focus();
  }

  function renderRoute(restoreModule = false) {
    const hash = location.hash.slice(1);
    const entry = navigation.flatMap(([, entries]) => entries).find(([id]) => id === hash) || navigation[0][1][0];
    const [id, title] = entry;
    if (id !== "map-view") mapPick = null;
    document.querySelectorAll("#module-nav a").forEach((item) => {
      if (item.hash === `#${id}`) item.setAttribute("aria-current", "page");
      else item.removeAttribute("aria-current");
    });
    const isModule = Object.hasOwn(modules, title);
    $("#workspace-name").textContent = title;
    $("#dashboard-overview").hidden = isModule;
    $("#response-panel").hidden = !isModule;
    const picker = $("#map-pick-status");
    picker.hidden = !mapPick;
    closeDrawer();
    if (isModule) {
      if (!restoreModule || title !== currentModule) openModule(title);
      $("#response-title").focus({ preventScroll: true });
      window.scrollTo(0, 0);
      return;
    }
    map?.invalidateSize();
    if (id === "assistant") {
      const toggle = $(".dg-chat-toggle");
      if (toggle?.getAttribute("aria-expanded") === "false") toggle.click();
      return;
    }
    document.getElementById(id)?.scrollIntoView();
  }

  document.addEventListener("DOMContentLoaded", () => {
    const nav = $("#module-nav");
    action($("#dashboard-sidebar"), "Close navigation", () => closeDrawer(true)).id = "drawer-close";
    for (const [group, entries] of navigation) {
      const section = element("section", null, nav);
      element("h2", group, section);
      for (const [id, label, glyph, lucide] of entries) {
        const item = link(section, "", `#${id}`);
        item.title = label;
        item.className = "side-link";
        item.append(icon(glyph, lucide), element("span", label));
        item.addEventListener("click", () => {
          if (location.hash === item.hash) renderRoute();
        });
      }
    }
    $("#module-toggle").append(icon("menu", "menu"));
    window.lucide?.createIcons();
    $("#module-toggle").onclick = () => {
      if (mobile.matches) drawerOpen = true;
      else collapsed = !collapsed;
      updateNavigation();
      if (drawerOpen) $("#drawer-close").focus();
    };
    $("#drawer-backdrop").onclick = () => closeDrawer(true);
    document.addEventListener("keydown", (event) => {
      if (!drawerOpen) return;
      if (event.key === "Escape") closeDrawer(true);
      if (event.key !== "Tab") return;
      const first = $("#drawer-close");
      const last = nav.lastElementChild.lastElementChild;
      const target = event.shiftKey && document.activeElement === first ? last
        : !event.shiftKey && document.activeElement === last ? first : null;
      if (target) {
        event.preventDefault();
        target.focus();
      }
    });
    mobile.addEventListener("change", () => closeDrawer());
    window.addEventListener("hashchange", () => renderRoute());
    document.addEventListener("dg-reveal-map", () => goToMap());
    action($("#map-pick-status"), "Cancel", () => finishMapPick());
    renderRoute();
    const notice = element("div", null, document.body);
    notice.className = "dg-permanent-notice";
    notice.append("DisasterGuard AI provides information and decision support. It is not an official warning or rescue service. ");
    link(notice, "India emergency number 112", "tel:112");
  });
})();
