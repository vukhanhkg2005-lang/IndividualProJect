"""Reference trim specifications and explicit on-battery consumption scenarios."""
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Vehicle:
    id: str
    name: str
    battery_kwh: float
    consumption_kwh_100km: float
    highway_kwh_100km: float
    charging_kw: float
    loaded_kg: int

    def public(self):
        return asdict(self)


# The legacy example remains the default for existing trips and API clients.
REFERENCE = Vehicle("reference", "Xe tham chiếu", 55, 18, 18, 99, 1900)
# Average power into the pack over the manufacturer's 10–70% fast-charge window.
def charging_average(capacity, minutes):
    return round(capacity * .60 * 60 / minutes, 2)


VEHICLES = {v.id: v for v in (
    Vehicle("vf5", "VinFast VF 5 Plus", 37.23, 15, 17.25, charging_average(37.23, 33), 1500),
    Vehicle("vf6", "VinFast VF 6 Eco", 59.6, 17, 19.55, charging_average(59.6, 25), 1800),
    Vehicle("vf8", "VinFast VF 8 Eco", 87.7, 23.76, 26.55, charging_average(87.7, 31), 2300),
)}
