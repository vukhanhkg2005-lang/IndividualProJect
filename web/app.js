"use strict";

const byId = id => document.getElementById(id);
const number = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 1 });
const format = value => Number.isFinite(value) ? number.format(value) : "—";
const storedTripKey = "dam-dien.trip";
let corridor = null;
let trip = null;
let busy = false;
let focused = false;
let polling = false;
let disconnected = false;
let nodes = new Map();
let regions = [], vehicles = [], places = null;
let previewVersion = 0, previewTimer, displayedRoute = "";
let chargePreviewVersion = 0, chargePreviewTimer, chargeEstimate = null;

function configuration() {
  return {origin: byId("origin").value, destination: byId("destination").value,
    vehicle_id: vehicleGarage.selected(), soc: Number(byId("soc").value),
    weather: document.querySelector('input[name="weather"]:checked').value};
}

function setEndpoints() {
  const region = regions.find(r => r.id === byId("region").value);
  for (const id of ["origin", "destination"]) {
    byId(id).replaceChildren(...region.nodes.map(n => new Option(n.name, n.id)));
  }
  byId("destination").value = region.nodes.at(-1).id;
  distinctDestination();
}

function distinctDestination() {
  const select = byId("destination");
  for (const option of select.options) option.disabled = option.value === byId("origin").value;
  if (select.selectedOptions[0]?.disabled) select.value = Array.from(select.options).find(o => !o.disabled).value;
}

function planForPreview() {
  if (!trip || (trip.origin || "start") !== byId("origin").value ||
      (trip.destination || "end") !== byId("destination").value ||
      (trip.vehicle_id || "reference") !== vehicleGarage.selected()) return null;
  return activePlan();
}

async function updatePreview() {
  const sequence = ++previewVersion;
  const form = configuration();
  const next = await request("/api/preview", form);
  if (sequence !== previewVersion) return;
  const key = form.origin + "/" + form.destination;
  corridor = next;
  byId("route-heading").textContent = next.title;
  byId("distance").textContent = format(next.distance_km) + " km";
  byId("expressway").textContent = format(next.highway_km) + " km";
  byId("range-estimate").textContent = format(next.range_km) + " km";
  byId("range-basis").textContent = format(next.available_kwh) + " kWh dùng được tới ngưỡng dự phòng · " +
    format(next.rate) + " kWh/100 km theo tuyến và thời tiết đã chọn.";
  if (key !== displayedRoute) {
    displayedRoute = key;
    stationExplorer.init(next, places);
  }
  stationExplorer.setPlan(planForPreview());
  controls();
}

function schedulePreview() {
  ++previewVersion;
  clearTimeout(previewTimer);
  byId("range-estimate").textContent = "…";
  byId("range-basis").textContent = "";
  previewTimer = setTimeout(() => updatePreview().catch(() => notify("Chưa tải được ước tính. Hãy thử lại.")), 100);
}

byId("region").addEventListener("change", () => { setEndpoints(); schedulePreview(); });
byId("origin").addEventListener("change", () => { distinctDestination(); schedulePreview(); });
byId("destination").addEventListener("change", schedulePreview);
byId("vehicle-garage").addEventListener("vehiclechange", schedulePreview);
byId("soc").addEventListener("input", schedulePreview);
for (const radio of document.querySelectorAll('input[name="weather"]')) radio.addEventListener("change", schedulePreview);

function remember(id) {
  try {
    if (id) sessionStorage.setItem(storedTripKey, id);
    else sessionStorage.removeItem(storedTripKey);
  } catch { /* The current tab also keeps the trip in memory. */ }
}

function remembered() {
  try { return sessionStorage.getItem(storedTripKey); }
  catch { return null; }
}

function tripPath(id) {
  return "/api/trips/" + encodeURIComponent(id);
}

async function request(path, body) {
  const options = body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body)
  };
  const response = await fetch(path, {
    ...options, credentials: "same-origin", cache: "no-store", signal: AbortSignal.timeout(8000)
  });
  const result = await response.json();
  if (!response.ok) {
    const message = typeof result.error === "string" ? result.error : "Chưa thể xử lý yêu cầu.";
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }
  return result;
}

function notify(message) {
  byId("error").textContent = message;
  byId("error").hidden = !message;
}

function place(id) { return nodes.get(id)?.name ?? "Điểm trên tuyến"; }
function activePlan() {
  if (!trip || trip.state === "blocked") return null;
  return trip.state === "pending" ? trip.proposal : trip.active;
}

function hasArrived() {
  return trip?.state === "completed";
}

function controls() {
  byId("create").disabled = busy || !corridor;
  byId("refresh").disabled = busy;
  byId("accept").disabled = busy || disconnected || !trip?.proposal?.safe;
  byId("reject").disabled = busy || disconnected;
  byId("ask").querySelector("button").disabled = busy || !corridor;
  byId("charge-stop").disabled = busy || disconnected;
  byId("charge-minutes").disabled = busy || disconnected;
  byId("charge-apply").disabled = busy || disconnected || !chargeEstimate?.safe;
  for (const button of document.querySelectorAll("[data-event]")) {
    const kind = button.dataset.event;
    const needsStation = ["full", "offline"].includes(kind);
    const simulatedPlan = trip?.previous_plan || activePlan();
    button.disabled = busy || disconnected || !["active", "pending"].includes(trip?.state) ||
      (kind === "advance" && trip.state !== "active") || (needsStation && !simulatedPlan?.stops?.length);
  }
}

async function act(operation) {
  if (busy) return;
  busy = true;
  controls();
  notify("");
  try {
    await operation();
  } catch (error) {
    if (error.status === 409 && trip) {
      try {
        showTrip(await request(tripPath(trip.id)));
        notify("Hành trình đã thay đổi. Kiểm tra phương án vừa cập nhật.");
      } catch { notify("Chưa tải được phiên bản mới. Hãy làm mới hành trình."); }
    } else {
      notify(error.status ? error.message : "Mất kết nối với máy chủ cục bộ. Hãy kiểm tra rồi thử lại.");
    }
  } finally {
    busy = false;
    controls();
  }
}

function element(tag, content, className) {
  const item = document.createElement(tag);
  if (content !== undefined) item.textContent = content;
  if (className) item.className = className;
  return item;
}

function metric(label, value) {
  const row = element("div");
  row.append(element("dt", label), element("dd", value));
  return row;
}

function stopDetails(stop) {
  const parts = ["Sạc " + format(stop.charge_min) + " phút"];
  if (stop.queue_min > 0) parts.unshift("Chờ " + format(stop.queue_min) + " phút");
  if (stop.amenity) parts.push(stop.amenity);
  return parts.join(" · ");
}

function renderLegs(plan) {
  const list = byId("legs");
  list.replaceChildren();
  if (!plan?.safe) return;
  const currentStop = plan.stops.find(stop => stop.id === trip.checkpoint);
  if (currentStop) {
    const row = element("li");
    row.append(element("strong", "Sạc tại " + currentStop.name),
      element("p", stopDetails(currentStop) + " · rời trạm với " + format(currentStop.departure_soc) + "% pin", "leg-info"));
    list.append(row);
  }
  for (const leg of plan.legs) {
    const item = element("li");
    const stop = plan.stops.find(entry => entry.id === leg.to_id);
    item.append(element("strong", place(leg.to_id)),
      element("p", format(leg.km) + " km từ " + place(leg.from_id) + " · " +
        format(leg.drive_min) + " phút lái · còn " + format(leg.arrival_soc) + "% pin", "leg-info"));
    if (stop) item.append(element("p", stopDetails(stop), "leg-info"));
    list.append(item);
  }
}

function chargeEdit() {
  return {revision: trip.revision, station_id: byId("charge-stop").value,
    minutes: Number(byId("charge-minutes").value)};
}

function scheduleChargePreview() {
  ++chargePreviewVersion;
  clearTimeout(chargePreviewTimer);
  chargeEstimate = null;
  byId("charge-minutes-label").value = byId("charge-minutes").value + " phút";
  byId("charge-estimate").textContent = "Đang tính pin và trạm kế tiếp…";
  byId("charge-estimate").dataset.unsafe = "false";
  controls();
  if (trip?.state !== "active" || byId("charge-tuner").hidden) return;
  const version = chargePreviewVersion, id = trip.id, edit = chargeEdit();
  chargePreviewTimer = setTimeout(async () => {
    try {
      const result = await request(tripPath(id) + "/charge-preview", edit);
      if (version !== chargePreviewVersion || trip?.id !== id || trip.revision !== edit.revision) return;
      chargeEstimate = result;
      byId("charge-estimate").dataset.unsafe = String(!result.safe);
      const added = result.added_stations.length ?
        " Cần thêm trạm trung gian: " + result.added_stations.map(place).join(", ") + "." : "";
      byId("charge-estimate").textContent =
        "Nạp thêm " + format(result.gain_soc) + "% pin (≈ " + format(result.gain_km) +
        " km). Rời trạm với " + format(result.departure_soc) + "% pin; tầm đi tới ngưỡng 10% ≈ " +
        format(result.range_km) + " km." + added + (result.safe ? "" : " " + result.message);
      controls();
    } catch (error) {
      if (version !== chargePreviewVersion) return;
      byId("charge-estimate").textContent = error.message || "Chưa tính được thời gian sạc.";
      byId("charge-estimate").dataset.unsafe = "true";
      controls();
    }
  }, 180);
}

function renderChargeTuner() {
  ++chargePreviewVersion;
  clearTimeout(chargePreviewTimer);
  chargeEstimate = null;
  const eligible = trip.state === "active" ? trip.active?.stops?.slice(0, -1) || [] : [];
  byId("charge-tuner").hidden = !eligible.length;
  if (!eligible.length) return;
  const selected = byId("charge-stop").value;
  byId("charge-stop").replaceChildren(...eligible.map(stop => new Option(stop.name, stop.id)));
  const chosen = eligible.find(stop => stop.id === selected) || eligible[0];
  byId("charge-stop").value = chosen.id;
  byId("charge-minutes").value = Math.min(120, Math.max(5, Math.round(chosen.charge_min)));
  scheduleChargePreview();
}

function showTrip(next) {
  setConnection(true);
  if (!trip || trip.id !== next.id || trip.revision !== next.revision) {
    byId("answer").hidden = true;
    byId("answer").textContent = "";
  }
  trip = next;
  remember(next.id);
  const plan = activePlan();
  const pending = next.state === "pending";
  const arrived = hasArrived();
  byId("trip").hidden = false;
  byId("focus-toggle").hidden = false;
  byId("create").textContent = "Lập hành trình mới";
  byId("trip-status").textContent = pending ? "CHỜ TÀI XẾ DUYỆT" : next.state === "blocked" ? "TẠM DỪNG" : arrived ? "HOÀN TẤT" : "ĐANG THEO DÕI";
  const nextLeg = plan?.legs?.[0];
  const currentStop = plan?.stops?.find(stop => stop.id === next.checkpoint);
  byId("trip-title").textContent = next.state === "blocked" ? "Chưa có lộ trình an toàn" :
    arrived ? "Đã đến " + place(next.checkpoint) :
    currentStop ? (pending ? "Đề xuất sạc tại " : "Sạc tại ") + currentStop.name :
    nextLeg ? (pending ? "Đề xuất đi đến " : "Tiếp theo: ") + place(nextLeg.to_id) : "Kế hoạch hành trình";
  byId("trip-message").textContent = next.message || plan?.message || "";
  const metrics = [metric("Pin tại " + place(next.checkpoint), format(next.soc) + "%")];
  if (plan?.safe && !arrived) {
    metrics.push(metric("Pin thấp nhất dự kiến", format(plan.min_soc) + "%"),
      metric("Thời gian còn lại", format(plan.total_min) + " phút"));
  }
  byId("trip-metrics").replaceChildren(...metrics);
  byId("review").hidden = !pending;
  byId("accept").textContent = "Dùng phương án mới";
  byId("reject").textContent = next.previous_plan ? "Giữ kế hoạch cũ" : "Dừng hành trình";
  const stop = plan?.stops?.[0];
  const adjustment = plan?.charge_adjustment;
  byId("review-detail").textContent = adjustment ?
    "Sạc " + adjustment.minutes + " phút tại " + place(adjustment.station_id) +
      (adjustment.added_stations.length ? "; thêm " + adjustment.added_stations.map(place).join(", ") : "") +
      ". Pin thấp nhất dự kiến " + format(plan.min_soc) + "%." :
    stop ? stop.name + " · " + stopDetails(stop) : pending ? "Phương án mới đi thẳng đến đích." : "";
  byId("simulator").hidden = !["active", "pending"].includes(next.state);
  byId("trip-profile").textContent = [place(next.origin || "start"), place(next.destination || "end")].join(" – ") + " · " + (vehicles.find(v => v.id === next.vehicle_id)?.name || "Xe tham chiếu");
  renderLegs(plan);
  renderChargeTuner();
  stationExplorer.setPlan(planForPreview());
  controls();
}

function setConnection(online) {
  disconnected = !online;
  byId("connection").hidden = online;
  byId("connection").textContent = online ? "" :
    "Mất kết nối với máy chủ cục bộ. Dữ liệu đang hiển thị là lần cập nhật cuối. Đang thử lại.";
  controls();
}

async function checkUpdates() {
  if (busy || polling || document.hidden || !trip || !["active", "pending"].includes(trip.state)) return;
  const id = trip.id;
  const revision = trip.revision;
  const stillCurrent = () => !busy && trip?.id === id && trip.revision === revision;
  polling = true;
  try {
    const latest = await request(tripPath(id));
    if (!stillCurrent()) return;
    setConnection(true);
    if (latest.revision > revision) {
      showTrip(latest);
      if (latest.state === "pending") byId("review").scrollIntoView({ block: "nearest" });
    }
  } catch {
    if (stillCurrent()) setConnection(false);
  } finally {
    polling = false;
  }
}

function scrollToTrip() {
  byId("trip-title").focus({ preventScroll: true });
  byId("trip").scrollIntoView({ block: "nearest" });
}

byId("soc").addEventListener("input", e => { byId("soc-readout").value = e.target.value + "%"; });
byId("setup").addEventListener("submit", e => {
  e.preventDefault();
  act(async () => {
    const next = await request("/api/trips", configuration());
    byId("answer").hidden = true;
    showTrip(next);
    scrollToTrip();
  });
});
byId("refresh").addEventListener("click", () => act(async () => {
  showTrip(await request(tripPath(trip.id)));
}));
byId("charge-stop").addEventListener("change", () => {
  const chosen = trip.active.stops.find(stop => stop.id === byId("charge-stop").value);
  byId("charge-minutes").value = Math.min(120, Math.max(5, Math.round(chosen.charge_min)));
  scheduleChargePreview();
});
byId("charge-minutes").addEventListener("input", scheduleChargePreview);
byId("charge-apply").addEventListener("click", () => act(async () => {
  showTrip(await request(tripPath(trip.id) + "/charge", chargeEdit()));
  scrollToTrip();
}));
for (const button of document.querySelectorAll("[data-event]")) {
  button.addEventListener("click", () => act(async () => {
    showTrip(await request(tripPath(trip.id) + "/event", { revision: trip.revision, kind: button.dataset.event }));
    scrollToTrip();
  }));
}
for (const decision of ["accept", "reject"]) {
  byId(decision).addEventListener("click", () => act(async () => {
    showTrip(await request(tripPath(trip.id) + "/decision", { revision: trip.revision, accept: decision === "accept" }));
    scrollToTrip();
  }));
}
byId("focus-toggle").addEventListener("click", () => {
  focused = !focused;
  document.body.classList.toggle("drive", focused);
  byId("focus-toggle").setAttribute("aria-pressed", String(focused));
  byId("focus-toggle").textContent = focused ? "Thoát chế độ lái xe" : "Chế độ lái xe";
});
byId("ask").addEventListener("submit", e => {
  e.preventDefault();
  const text = byId("question").value.trim();
  if (!text) return;
  act(async () => {
    const body = { text };
    if (trip) body.trip_id = trip.id;
    const result = await request("/api/ask", body);
    byId("answer").hidden = false;
    byId("answer").textContent = result.answer;
  });
});

window.setInterval(checkUpdates, 2000);
document.addEventListener("visibilitychange", checkUpdates);

act(async () => {
  [regions, vehicles, places] = await Promise.all([request("/api/regions"), request("/api/vehicles"), request("/api/places")]);
  nodes = new Map(regions.flatMap(r => r.nodes.map(n => [n.id, n])));
  for (const r of regions) byId("region").add(new Option(r.name, r.id));
  vehicleGarage.init(vehicles);
  setEndpoints();
  const id = remembered();
  if (id) {
    try {
      const saved = await request(tripPath(id));
      if (saved.origin) {
        const region = regions.find(r => r.nodes.some(n => n.id === saved.origin));
        byId("region").value = region.id;
        setEndpoints();
        byId("origin").value = saved.origin;
        distinctDestination();
        byId("destination").value = saved.destination;
        byId("soc").value = saved.initial_soc ?? saved.soc;
        byId("soc-readout").value = byId("soc").value + "%";
        document.querySelector('input[name="weather"][value="' + saved.weather + '"]').checked = true;
        vehicleGarage.restore(saved.vehicle_id);
      }
      showTrip(saved);
    }
    catch (error) {
      if (error.status !== 403 && error.status !== 404) throw error;
      remember(null);
      notify("Phiên trước đã đóng. Bạn có thể lập hành trình mới.");
    }
  }
  clearTimeout(previewTimer);
  await updatePreview();
});
