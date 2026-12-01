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
  return trip && (trip.state === "completed" || trip.checkpoint === corridor?.nodes.at(-1).id);
}

function controls() {
  byId("create").disabled = busy || !corridor;
  byId("refresh").disabled = busy;
  byId("accept").disabled = busy || disconnected || !trip?.proposal?.safe;
  byId("reject").disabled = busy || disconnected;
  byId("ask").querySelector("button").disabled = busy || !corridor;
  for (const button of document.querySelectorAll("[data-event]")) {
    const needsStation = ["full", "offline"].includes(button.dataset.event);
    button.disabled = busy || disconnected || trip?.state !== "active" || hasArrived() ||
      (needsStation && !trip.active?.stops?.length);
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
  const stop = plan?.stops?.[0];
  byId("review-detail").textContent = stop ? stop.name + " · " + stopDetails(stop) :
    pending ? "Phương án mới đi thẳng đến đích." : "";
  byId("simulator").hidden = next.state !== "active" || arrived;
  byId("selected-legend").hidden = !(plan?.stops?.length);
  byId("selected-legend").lastChild.textContent = pending ? " Điểm sạc đề xuất" : " Điểm sạc đã chọn";
  renderLegs(plan);
  drawMap();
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

function drawMap() {
  if (!corridor) return;
  const canvas = byId("route-map");
  const { width, height } = canvas.getBoundingClientRect();
  if (width < 1 || height < 1) return;
  const ratio = Math.min(window.devicePixelRatio || 1, 2);
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  const ctx = canvas.getContext("2d");
  ctx.scale(ratio, ratio);
  ctx.lineWidth = 1;
  ctx.strokeStyle = "#294c42";
  const grid = 26;
  ctx.beginPath();
  for (let x = grid; x < width; x += grid) { ctx.moveTo(x, 0); ctx.lineTo(x, height); }
  for (let y = grid; y < height; y += grid) { ctx.moveTo(0, y); ctx.lineTo(width, y); }
  ctx.stroke();
  const route = corridor.nodes;
  const projection = Math.cos(route[0].lat * Math.PI / 180);
  const project = (lon, lat) => ({ x: lon * projection, y: -lat });
  const coords = route.map(node => project(node.lon, node.lat));
  const line = corridor.geometry?.length > 1 ? corridor.geometry.map(([lon, lat]) => project(lon, lat)) : coords;
  const points = [...coords, ...line];
  const xs = points.map(p => p.x), ys = points.map(p => p.y);
  const left = Math.min(...xs), top = Math.min(...ys);
  const dx = Math.max(...xs) - left, dy = Math.max(...ys) - top;
  const scale = Math.min((width - 64) / Math.max(dx, .001), (height - 78) / Math.max(dy, .001));
  const screen = p => ({
    x: (width - dx * scale) / 2 + (p.x - left) * scale,
    y: (height - dy * scale) / 2 + (p.y - top) * scale
  });
  const pos = coords.map(screen);
  const linePos = line.map(screen);
  function routeLine(color, strokeWidth) {
    ctx.beginPath();
    linePos.forEach((p, i) => { if (i) ctx.lineTo(p.x, p.y); else ctx.moveTo(p.x, p.y); });
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    ctx.strokeStyle = color;
    ctx.lineWidth = strokeWidth;
    ctx.stroke();
  }
  routeLine("#375a46", 13);
  routeLine("#c3ec93", 3.5);
  const stops = new Set(activePlan()?.stops?.map(stop => stop.id));
  route.forEach((node, i) => {
    const p = pos[i];
    const end = i === 0 || i === pos.length - 1;
    const picked = stops.has(node.id);
    ctx.beginPath();
    ctx.arc(p.x, p.y, end ? 7 : picked ? 5.5 : 4, 0, 2 * Math.PI);
    ctx.fillStyle = end ? "#cef89a" : picked ? "#fff" : "#163d33";
    ctx.fill();
    ctx.strokeStyle = end ? "#214633" : picked ? "#54844f" : "#c8d9cc";
    ctx.lineWidth = 2;
    ctx.stroke();
    if (end) {
      ctx.font = "600 13px 'Segoe UI', sans-serif";
      const label = node.name;
      const widthNeeded = Math.min(width - 14, ctx.measureText(label).width + 14);
      const x = Math.max(5, Math.min(width - widthNeeded - 5, p.x - widthNeeded / 2));
      const y = p.y + (i === 0 ? 13 : -34);
      ctx.fillStyle = "#163a31";
      ctx.fillRect(x, y, widthNeeded, 21);
      ctx.fillStyle = "#f0f7ed";
      ctx.fillText(label, x + 7, y + 15, widthNeeded - 14);
    }
  });
  canvas.setAttribute("aria-label", "Sơ đồ hành lang từ " + route[0].name + " đến " + route.at(-1).name);
}

byId("soc").addEventListener("input", e => { byId("soc-readout").value = e.target.value + "%"; });
byId("setup").addEventListener("submit", e => {
  e.preventDefault();
  act(async () => {
    const next = await request("/api/trips", {
      soc: Number(byId("soc").value), weather: document.querySelector('input[name="weather"]:checked').value
    });
    byId("answer").hidden = true;
    showTrip(next);
    scrollToTrip();
  });
});
byId("refresh").addEventListener("click", () => act(async () => {
  showTrip(await request(tripPath(trip.id)));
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
new ResizeObserver(drawMap).observe(byId("route-map"));
window.setInterval(checkUpdates, 2000);
document.addEventListener("visibilitychange", checkUpdates);

act(async () => {
  corridor = await request("/api/corridor");
  const route = corridor.nodes;
  byId("osm-credit").hidden = !corridor.geometry?.length;
  nodes = new Map(route.map(n => [n.id, n]));
  byId("route-heading").textContent = route[0].name + " — " + route.at(-1).name;
  byId("distance").replaceChildren(document.createTextNode(format(route.at(-1).km - route[0].km)), element("small", " km"));
  byId("stations").replaceChildren(document.createTextNode(String(route.filter(n => n.charger_kw > 0).length)), element("small", " trạm"));
  drawMap();
  const id = remembered();
  if (id) {
    try { showTrip(await request(tripPath(id))); }
    catch (error) {
      if (error.status !== 403 && error.status !== 404) throw error;
      remember(null);
      notify("Phiên trước đã đóng. Bạn có thể lập hành trình mới.");
    }
  }
});
