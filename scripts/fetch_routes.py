"""Refresh the offline directional legs through the fixed public corridor waypoints."""
import bisect
import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

from fetch_corridor import ROOT, fetch, meters

OUTPUT = ROOT / "data/segments.json"
INTERVALS = 5


def elevation_points(geometry):
    lengths = [0.]
    for a, b in zip(geometry, geometry[1:]):
        lengths.append(lengths[-1] + meters(a[::-1], b[::-1]))
    if not lengths[-1]:
        raise ValueError("empty road geometry")
    points = [geometry[0]]
    for i in range(1, INTERVALS):
        target = lengths[-1] * i / INTERVALS
        j = bisect.bisect_left(lengths, target)
        fraction = (target-lengths[j-1]) / (lengths[j]-lengths[j-1])
        points.append([round(a + (b-a)*fraction, 6) for a,b in zip(geometry[j-1], geometry[j])])
    return [*points, geometry[-1]]


def direction(nodes, sources):
    via = ";".join(f'{n["lon"]},{n["lat"]}' for n in nodes)
    url = ("https://router.project-osrm.org/route/v1/driving/" + via +
           "?steps=true&overview=false&geometries=geojson")
    route = json.loads(fetch(url, sources))
    if route.get("code") != "Ok" or len(route["routes"][0]["legs"]) != len(nodes) - 1:
        raise ValueError("OSRM did not route every leg")
    segments, samples = {}, []
    for start, end, leg in zip(nodes, nodes[1:], route["routes"][0]["legs"]):
        geometry, highways = [], []
        for step in leg["steps"]:
            for point in step["geometry"]["coordinates"]:
                if not geometry or geometry[-1] != point:
                    geometry.append(point)
            name = step.get("name", "")
            if step["distance"] > 0 and ("motorway" in step.get("classes", []) or "cao tốc" in name.casefold()):
                highways.append({"name": name, "km": round(step["distance"] / 1000, 4)})
        samples.extend(elevation_points(geometry))
        segments[start["id"] + "/" + end["id"]] = {
            "km": round(leg["distance"] / 1000, 4), "drive_min": round(leg["duration"] / 60, 3),
            "geometry": geometry, "highway_km": round(sum(h["km"] for h in highways), 4),
            "highway_steps": highways,
        }
    lat, lon = (",".join(str(p[i]) for p in samples) for i in (1, 0))
    dem = json.loads(fetch(f"https://api.open-meteo.com/v1/elevation?latitude={lat}&longitude={lon}", sources))["elevation"]
    if len(dem) != len(samples) or not all(type(v) in (int, float) and math.isfinite(v) for v in dem):
        raise ValueError("DEM did not return elevation for every sample")
    for j, segment in enumerate(segments.values()):
        z = dem[j*(INTERVALS+1):(j+1)*(INTERVALS+1)]
        segment["ascent_m"] = round(sum(max(0., b-a) for a,b in zip(z, z[1:])), 1)
    return segments


def main():
    nodes = json.loads((ROOT / "data/corridor.json").read_text(encoding="utf-8"))["nodes"]
    sources = []
    tmp = None
    scratch = ROOT / ".local" / "refresh"
    try:
        segments = direction(nodes, sources)
        segments.update(direction(list(reversed(nodes)), sources))
        result = {
            "segments": segments, "sources": sources, "fetched_utc": datetime.now(timezone.utc).isoformat(),
            "attribution": "Road geometry and directions © OpenStreetMap contributors (ODbL), via OSRM. Elevation: Open-Meteo and Copernicus DEM GLO-90. See docs/DATA.md.",
            "method": f"Two OSRM routes via all eight waypoints, one per direction. km and drive_min are leg estimates. ascent_m sums positive elevation changes over {INTERVALS} equal-length intervals per leg. highway_km counts OSRM step distances on class motorway or names explicitly containing 'cao tốc'. Unclassified links and unnamed sections may be missed.",
        }
        scratch.mkdir(exist_ok=True, parents=True)
        with NamedTemporaryFile(dir=scratch, mode="w", encoding="utf-8", delete=False) as f:
            tmp = Path(f.name)
            json.dump(result, f, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            f.write("\n")
        os.replace(tmp, OUTPUT)
    except (OSError, KeyError, ValueError) as e:
        print(f"Refresh failed, snapshot retained: {e}", file=sys.stderr)
        return 1
    finally:
        if tmp:
            tmp.unlink(missing_ok=True)
    for k, v in segments.items():
        print(k, v["km"], "km,", v["highway_km"], "km on named/classified expressways")
    return 0


if __name__ == "__main__":
    sys.exit(main())
