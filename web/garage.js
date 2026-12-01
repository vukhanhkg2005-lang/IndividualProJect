(() => {
  "use strict";

  const pictures = {
    vf5: {src: "/vehicles/vf5.webp", source: "https://shop.vinfastauto.com/on/demandware.static/-/Sites-app_vinfast_vn-Library/default/dw6ced7913/images/PDP/VF5/vf5-15.png"},
    vf6: {src: "/vehicles/vf6.webp", source: "https://shop.vinfastauto.com/on/demandware.static/-/Sites-app_vinfast_vn-Library/default/dwf17afb72/images/VF6/JB12V/CE1W.webp"},
    vf8: {src: "/vehicles/vf8.webp", source: "https://static-cms-prod.vinfastauto.com/img-car_1657263174_1658395669.png"},
  };
  let selectedId = "vf6";

  function init(vehicles) {
    const host = document.getElementById("vehicle-garage");
    if (!host) return;
    const valid = vehicles.filter(vehicle => Object.hasOwn(pictures, vehicle.id));
    if (!valid.length) return;
    if (!valid.some(vehicle => vehicle.id === selectedId)) selectedId = valid[0].id;

    host.innerHTML = `<div class="vg-field"><label for="vg-model">Mẫu xe</label><select id="vg-model"></select></div>
      <div class="vg-stage"><div class="vg-sheen" aria-hidden="true"></div>
        <img class="vg-car" alt="" width="1100" height="550" decoding="async">
      </div>
      <p class="vg-caption">Ảnh xe VinFast · <a class="vg-source" target="_blank" rel="noreferrer">Nguồn ảnh</a></p>
      <div class="vg-spec" aria-live="polite"></div>`;
    const select = host.querySelector("select");
    const car = host.querySelector(".vg-car");
    const source = host.querySelector(".vg-source");
    const spec = host.querySelector(".vg-spec");
    for (const vehicle of valid) select.add(new Option(vehicle.name, vehicle.id));
    select.value = selectedId;

    const number = value => new Intl.NumberFormat("vi-VN", {maximumFractionDigits: 2}).format(value);
    const setVehicle = () => {
      selectedId = select.value;
      const vehicle = valid.find(item => item.id === selectedId);
      car.src = pictures[selectedId].src;
      car.alt = vehicle.name + " nhìn từ phía trước";
      source.href = pictures[selectedId].source;
      spec.textContent = `Pin khả dụng ${number(vehicle.battery_kwh)} kWh · Sạc nhanh trung bình 10–70% ≈ ${number(vehicle.charging_kw)} kW.`;
      const rates = document.createElement("div");
      rates.textContent = `Mô phỏng đường thường ${number(vehicle.consumption_kwh_100km)} · cao tốc ${number(vehicle.highway_kwh_100km)} kWh/100 km.`;
      spec.append(rates);
      host.querySelector(".vg-stage").classList.remove("vg-reveal");
      void host.querySelector(".vg-stage").offsetWidth;
      host.querySelector(".vg-stage").classList.add("vg-reveal");
    };
    select.addEventListener("change", () => {
      setVehicle();
      host.dispatchEvent(new CustomEvent("vehiclechange", {bubbles: true, detail: {id: selectedId}}));
    });
    setVehicle();
  }

  window.vehicleGarage = {
    init,
    selected: () => selectedId,
    restore(id) {
      const select = document.getElementById("vg-model");
      if (select && Object.hasOwn(pictures, id) && select.value !== id) {
        select.value = id;
        select.dispatchEvent(new Event("change"));
      }
    }
  };
})();
