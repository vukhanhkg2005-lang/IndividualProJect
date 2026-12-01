"use strict";

window.stationExplorer = (() => {
  const labels = { all: "Tất cả", food: "Ăn uống", play: "Vui chơi", rest: "Nghỉ ngơi" };
  const glyphs = { food: "Ă", play: "V", rest: "N" };
  const kinds = {
    restaurant: "Nhà hàng", cafe: "Cà phê", fast_food: "Ăn nhanh", food_court: "Khu ẩm thực",
    park: "Công viên", playground: "Sân chơi", attraction: "Điểm tham quan", museum: "Bảo tàng",
    bench: "Ghế nghỉ", toilets: "Nhà vệ sinh", shelter: "Mái che", hotel: "Khách sạn",
    convenience: "Cửa hàng tiện lợi", ice_cream: "Kem", cinema: "Rạp chiếu phim"
  };
  const majorRoads = new Set(["motorway", "trunk", "primary", "secondary", "tertiary"]);
  const state = { category: "all", search: "", selectedPlace: null, userPickedStation: false, plan: null };
  const view = {};
  let map, tiles, background, streets, poiMarkers, routeLayer, stationMarkers, station, stations, dataset, resize;
  let denseRegion = false;
  const pins = new Map();
  const listButtons = new Map();

  function make(tag, text, className) {
    const el = document.createElement(tag);
    if (text != null) el.textContent = text;
    if (className) el.className = className;
    return el;
  }

  function button(text, action, className) {
    const el = make("button", text, className);
    el.type = "button";
    el.addEventListener("click", action);
    return el;
  }

  function normalize(text) {
    return String(text || "").normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replaceAll("đ", "d").trim();
  }

  function localData() {
    return dataset.stations?.[station.id] || {};
  }

  function upcoming() {
    return state.plan?.safe ? state.plan.stops : [];
  }

  function plannedStop() {
    return upcoming().find(stop => stop.id === station.id);
  }

  function location(lat, lon) {
    return Number.isFinite(lat) && Math.abs(lat) <= 90 && Number.isFinite(lon) && Math.abs(lon) <= 180;
  }

  function lineCoordinates(points) {
    return (points || []).filter(p => Array.isArray(p) && location(p[1], p[0])).map(([lon, lat]) => [lat, lon]);
  }

  function localWalk(place) {
    const minutes = place.walk_min;
    return Number.isFinite(minutes) ? Math.ceil(minutes) + " phút đi bộ" : "Chưa rõ thời gian đi bộ";
  }

  function fitText(place) {
    const stop = plannedStop();
    if (!stop || !Number.isFinite(place.walk_min) || !Number.isFinite(place.visit_min)) return "";
    const need = Math.ceil(2 * place.walk_min + place.visit_min);
    return need <= stop.charge_min ? "Kịp trong " + Math.ceil(stop.charge_min) + " phút sạc" :
      "Cần " + need + " phút cả đi, nghỉ và về";
  }

  function visitFits(place, stop) {
    return stop && 2 * place.walk_min + place.visit_min <= stop.charge_min;
  }

  function nameOfKind(place) {
    return kinds[place.kind] || labels[place.category] || "Địa điểm";
  }

  function makePin(symbol, className) {
    const face = make("span", symbol, "sx-pin-face");
    return L.divIcon({ html: face, className: "sx-pin " + className,
      iconSize: [28, 28], iconAnchor: [14, 14], tooltipAnchor: [13, 0], popupAnchor: [0, -15] });
  }

  function showStationMarkers(corridor) {
    const ends = [corridor.nodes[0], corridor.nodes.at(-1)];
    for (const node of ends) {
      if (!location(node.lat, node.lon)) continue;
      L.circleMarker([node.lat, node.lon], { radius: 5, color: "#d5af74", weight: 2, fillColor: "#f6e1b7",
        fillOpacity: 1, interactive: false }).addTo(map)
        .bindTooltip(make("span", node.name), { permanent: true, direction: "top", className: "sx-label" });
    }
    for (const node of stations) {
      const marker = L.marker([node.lat, node.lon], {
        icon: makePin("ϟ", "sx-station"), title: "Trạm " + node.name, alt: "Trạm " + node.name
      }).bindTooltip(make("span", node.name), { direction: "right", className: "sx-label" });
      marker.on("click", () => chooseStation(node.id, true));
      marker.addTo(map);
      stationMarkers.set(node.id, marker);
    }
  }

  function markStations() {
    const stopIds = new Set(upcoming().map(stop => stop.id));
    for (const [id, marker] of stationMarkers) {
      const icon = marker.getElement();
      icon.classList.toggle("sx-current", id === station.id);
      icon.classList.toggle("sx-planned", stopIds.has(id));
      marker.setZIndexOffset(id === station.id ? 900 : stopIds.has(id) ? 600 : 300);
    }
    for (const option of view.select.options) {
      const node = stations.find(n => n.id === option.value);
      option.textContent = node.name + (stopIds.has(node.id) ? " · trong phương án" : "");
    }
  }

  function drawStreets() {
    streets.clearLayers();
    for (const street of localData().streets || []) {
      const coords = lineCoordinates(street.points);
      if (coords.length < 2) continue;
      const major = majorRoads.has(street.kind);
      if (denseRegion) {
        const line = L.polyline(coords, { color: major ? "#8d775d" : "#62645f",
          weight: major ? 2.2 : 1.2, opacity: major ? .75 : .5,
          interactive: Boolean(street.name), pane: "localStreets" }).addTo(streets);
        if (street.name) line.bindTooltip(make("span", street.name), { sticky: true, className: "sx-label" });
        continue;
      }
      L.polyline(coords, { color: major ? "#595044" : "#373b3d", weight: major ? 6 : 3.5,
        opacity: .9, interactive: false, pane: "localStreets" }).addTo(streets);
      const centerLine = L.polyline(coords, { color: major ? "#9f8261" : "#777977", weight: major ? 3.5 : 1.6,
        opacity: 1, interactive: Boolean(street.name), pane: "localStreets" }).addTo(streets);
      if (street.name) centerLine.bindTooltip(make("span", street.name), { sticky: true, className: "sx-label" });
    }
  }

  function focusStation() {
    const points = [[station.lat, station.lon], ...(localData().places || [])
      .filter(p => location(p.lat, p.lon)).map(p => [p.lat, p.lon])];
    if (points.length === 1) map.setView(points[0], 16, { animate: false });
    else map.fitBounds(points, { padding: [40, 45], maxZoom: 16, animate: false });
  }

  function chooseStation(id, fromUser) {
    station = stations.find(n => n.id === id);
    if (!station) return;
    if (fromUser) state.userPickedStation = true;
    state.selectedPlace = null;
    view.select.value = station.id;
    markStations();
    drawStreets();
    renderPlaces();
    focusStation();
  }

  function placePopup(place) {
    const box = make("div", null, "sx-popup");
    box.append(make("strong", place.name), make("span", nameOfKind(place) + " · " + localWalk(place)));
    const fit = fitText(place);
    if (fit) box.append(make("span", fit));
    return box;
  }

  function choosePlace(index, fromMarker) {
    if (!pins.has(index) && listButtons.has(index)) {
      makePlaceMarker(localData().places[index], index).addTo(poiMarkers);
    }
    if (!pins.has(index)) return;
    state.selectedPlace = index;
    const pin = pins.get(index);
    for (const [id, marker] of pins) {
      marker.getElement()?.classList.toggle("sx-focused", id === index);
      listButtons.get(id)?.setAttribute("aria-pressed", String(id === index));
    }
    if (fromMarker) {
      const item = listButtons.get(index);
      const offset = item.offsetTop - view.list.offsetTop;
      view.list.scrollTop = Math.max(0, offset - 5);
    } else {
      map.setView(pin.getLatLng(), Math.max(map.getZoom(), 16), { animate: false });
    }
    pin.openPopup();
  }

  function makePlaceMarker(place, index) {
    const kind = Object.hasOwn(glyphs, place.category) ? place.category : "rest";
    const pin = L.marker([place.lat, place.lon], {
      icon: makePin(glyphs[kind], "sx-poi sx-" + kind), title: place.name, alt: place.name
    }).bindPopup(placePopup(place), { closeButton: true, autoPan: false });
    pin.on("click", () => choosePlace(index, true));
    pins.set(index, pin);
    return pin;
  }

  function renderPlaces() {
    view.list.replaceChildren();
    poiMarkers.clearLayers();
    pins.clear();
    listButtons.clear();
    const stop = plannedStop();
    const entries = (localData().places || []).map((place, index) => ({ place, index }))
      .filter(({ place }) => location(place.lat, place.lon) && (!state.search ||
        normalize([place.name, nameOfKind(place), labels[place.category]].join(" ")).includes(state.search)) &&
        (state.category === "all" || state.category === place.category))
      .sort((a, b) => Number(visitFits(b.place, stop)) - Number(visitFits(a.place, stop)) ||
        a.place.distance_m - b.place.distance_m);
    const markerLimit = denseRegion ? 36 : Infinity;
    const mapIndexes = new Set([...entries].sort((a, b) => a.place.distance_m - b.place.distance_m)
      .slice(0, markerLimit).map(entry => entry.index));
    for (const { place, index } of entries) {
      const kind = Object.hasOwn(glyphs, place.category) ? place.category : "rest";
      if (mapIndexes.has(index)) makePlaceMarker(place, index).addTo(poiMarkers);
      const row = make("li");
      const entry = button(null, () => choosePlace(index, false), "sx-result");
      const description = make("span", null, "sx-description");
      const distance = Number.isFinite(place.distance_m) ? " · " + Math.round(place.distance_m) + " m" : "";
      description.append(make("strong", place.name),
        make("small", nameOfKind(place) + " · " + localWalk(place) + distance));
      const fit = fitText(place);
      if (fit) description.append(make("small", fit));
      entry.append(make("span", glyphs[kind], "sx-key sx-" + kind), description);
      entry.setAttribute("aria-pressed", "false");
      row.append(entry);
      view.list.append(row);
      listButtons.set(index, entry);
    }
    view.meta.textContent = (station.station_location === "ocm" ? "Vị trí theo Open Charge Map" : "Vị trí trạm giả lập") +
      (stop ? " · Dự kiến sạc " + Math.ceil(stop.charge_min) + " phút" : "") + " · " + entries.length + " địa điểm" +
      (entries.length > markerLimit ? " · " + markerLimit + " gần nhất trên bản đồ, chọn từ danh sách để xem thêm" : "");
    if (!entries.length) view.list.append(make("li", (localData().places || []).length ?
      "Chưa có kết quả khớp bộ lọc." : "Bản lưu chưa có tiện ích quanh trạm này.", "sx-empty"));
    if (listButtons.has(state.selectedPlace)) choosePlace(state.selectedPlace, true);
    else state.selectedPlace = null;
  }

  function toggleLayer() {
    if (tiles) {
      map.removeLayer(tiles);
      tiles = null;
      background?.addTo(map);
      streets.addTo(map);
      view.online.setAttribute("aria-pressed", "false");
      view.online.textContent = "Bật nền OSM trực tuyến";
      view.note.textContent = "Đang dùng bản đồ đã lưu tại máy.";
      return;
    }
    view.online.setAttribute("aria-pressed", "true");
    view.online.textContent = "Dùng bản đồ cục bộ";
    view.note.textContent = "Đang tải nền trực tuyến từ OpenStreetMap.";
    const layer = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19, noWrap: true, crossOrigin: "anonymous", referrerPolicy: "strict-origin-when-cross-origin",
      updateWhenIdle: true, updateWhenZooming: false, keepBuffer: 1
    });
    tiles = layer;
    let failed = false;
    layer.on("tileerror", () => {
      if (failed || tiles !== layer) return;
      failed = true;
      toggleLayer();
      view.note.textContent = "Nền trực tuyến chưa tải được. Đã chuyển về đường phố lưu tại máy.";
    }).on("load", () => {
      if (tiles === layer) view.note.textContent = "Đang dùng nền trực tuyến của OpenStreetMap.";
    });
    streets.remove();
    background?.remove();
    layer.addTo(map);
  }

  function init(corridor, places) {
    const root = document.getElementById("station-explorer");
    if (!root) return;
    resize?.disconnect();
    map?.remove();
    map = null;
    station = null;
    background = null;
    root.replaceChildren();
    dataset = places || {};
    denseRegion = corridor.nodes.some(node => node.id.startsWith("vt_"));
    stations = corridor.nodes.filter(n => n.charger_kw > 0 && location(n.lat, n.lon));
    if (!stations.length || !window.L) {
      root.append(make("p", "Chưa tải được bản đồ khu vực trạm.", "sx-empty"));
      return;
    }
    tiles = null;
    state.userPickedStation = false;
    state.category = "all";
    state.search = "";
    const title = make("h2", "Khám phá quanh trạm");
    title.id = "sx-title";
    root.setAttribute("aria-labelledby", title.id);
    const header = make("div", null, "sx-header");
    header.append(title);
    const selectLabel = make("label", "Chọn trạm", "sx-station-choice");
    view.select = make("select");
    view.select.addEventListener("change", () => chooseStation(view.select.value, true));
    for (const n of stations) { const option = make("option", n.name); option.value = n.id; view.select.append(option); }
    selectLabel.append(view.select);
    header.append(selectLabel);
    const layout = make("div", null, "sx-layout");
    const mapCard = make("div", null, "sx-card");
    const canvas = make("div", null, "sx-map");
    canvas.setAttribute("aria-label", "Bản đồ tương tác của trạm và tiện ích xung quanh");
    const tools = make("div", null, "sx-tools");
    view.online = button("Bật nền OSM trực tuyến", toggleLayer, "quiet");
    view.online.setAttribute("aria-pressed", "false");
    view.online.title = "Gửi vùng bản đồ đang xem tới OpenStreetMap để tải nền";
    tools.append(button("Toàn tuyến", () => map.fitBounds(routeLayer.getBounds(), {
      padding: [24, 26], maxZoom: 12, animate: false
    }), "quiet"), button("Quanh trạm", focusStation, "quiet"), view.online);
    view.note = make("p", "Đang dùng bản đồ đã lưu tại máy.", "sx-note");
    view.note.setAttribute("role", "status");
    const attribution = make("a", "© OpenStreetMap contributors");
    attribution.href = "https://www.openstreetmap.org/copyright";
    attribution.target = "_blank"; attribution.rel = "noopener noreferrer";
    const credit = make("div", null, "sx-credit"); credit.append(view.note, attribution);
    mapCard.append(canvas, tools, credit);
    const side = make("aside", null, "sx-side");
    const searchLabel = make("label", "Tìm tiện ích", "sx-search");
    const search = make("input");
    search.type = "search"; search.placeholder = "Tên hoặc loại địa điểm";
    search.addEventListener("input", () => { state.search = normalize(search.value); renderPlaces(); });
    searchLabel.append(search);
    const chips = make("div", null, "sx-chips");
    for (const [key, caption] of Object.entries(labels)) {
      const chip = button(caption, () => {
        state.category = key;
        for (const option of chips.children) option.setAttribute("aria-pressed", String(option === chip));
        renderPlaces();
      });
      chip.setAttribute("aria-pressed", String(key === "all"));
      chips.append(chip);
    }
    view.meta = make("p", null, "sx-meta"); view.meta.setAttribute("aria-live", "polite");
    view.list = make("ul", null, "sx-list");
    side.append(searchLabel, chips, view.meta, view.list);
    layout.append(mapCard, side);
    root.append(header, layout);
    map = L.map(canvas, { preferCanvas: true, attributionControl: false, zoomControl: false, minZoom: 7, maxZoom: 19,
      scrollWheelZoom: false, zoomAnimation: false, fadeAnimation: false }).setView([stations[0].lat, stations[0].lon], 15);
    L.control.zoom({ position: "topright", zoomInTitle: "Phóng to", zoomOutTitle: "Thu nhỏ" }).addTo(map);
    L.control.scale({ position: "bottomleft", imperial: false }).addTo(map);
    map.createPane("regionalBase").style.zIndex = "300";
    map.createPane("localStreets").style.zIndex = "350";
    if (dataset.overview?.type === "FeatureCollection") {
      canvas.classList.add("sx-sea");
      const styles = {
        land: { stroke: false, fillColor: "#252a2b", fillOpacity: 1 },
        urban: { stroke: false, fillColor: "#353533", fillOpacity: .95 },
        lake: { stroke: false, fillColor: "#1d3339", fillOpacity: 1 },
        river: { color: "#41616a", weight: 2, opacity: .9 },
        road: { color: "#89775e", weight: 2, opacity: .9 }
      };
      background = L.layerGroup().addTo(map);
      for (const [kind, style] of Object.entries(styles)) {
        if (denseRegion && kind === "road") continue;
        L.geoJSON(dataset.overview, { pane: "regionalBase", interactive: false,
          filter: feature => feature.properties?.kind === kind, style }).addTo(background);
      }
    }
    streets = L.layerGroup().addTo(map);
    poiMarkers = L.layerGroup().addTo(map);
    stationMarkers = new Map();
    const route = lineCoordinates(corridor.geometry);
    routeLayer = L.polyline(route.length > 1 ? route : corridor.nodes.map(n => [n.lat, n.lon]), {
      color: "#e3b77a", weight: 4, opacity: .9, interactive: false
    }).addTo(map);
    showStationMarkers(corridor);
    const initial = stations.find(n => n.id === upcoming()[0]?.id) ||
      stations.find(n => dataset.stations?.[n.id]?.places?.length) || stations[0];
    chooseStation(initial.id, false);
    map.fitBounds(routeLayer.getBounds(), { padding: [28, 30], maxZoom: 14, animate: false });
    const displayDetail = () => {
      if (map.getZoom() >= 13) {
        poiMarkers.addTo(map);
        if (!tiles) streets.addTo(map);
      } else {
        poiMarkers.remove();
        streets.remove();
      }
    };
    displayDetail();
    map.on("zoomend", displayDetail);
    resize = new ResizeObserver(() => map.invalidateSize({ pan: false }));
    resize.observe(canvas);
  }

  function setPlan(plan) {
    const previous = JSON.stringify(upcoming().map(s => [s.id, s.charge_min]));
    state.plan = plan || null;
    const stops = upcoming();
    if (!map || !station || previous === JSON.stringify(stops.map(s => [s.id, s.charge_min]))) return;
    if (!state.userPickedStation && stations.some(n => n.id === stops[0]?.id) && stops[0].id !== station.id) {
      chooseStation(stops[0].id, false);
    } else {
      markStations();
      renderPlaces();
    }
  }

  return { init, setPlan };
})();
