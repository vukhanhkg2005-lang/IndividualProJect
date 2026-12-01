"""Clip public-domain Natural Earth 1:10m layers for the offline corridor overview."""
import hashlib
import io
import json
import os
from pathlib import Path
import urllib.request
import zipfile

import shapefile
from shapely.geometry import box, mapping, shape

ROOT = Path(__file__).resolve().parents[1]
BBOX = (105.4, 9.7, 109.4, 16.7)
LAYERS = [
    ("physical", "land", "land"), ("cultural", "urban_areas", "urban"),
    ("physical", "lakes", "lake"), ("physical", "rivers_lake_centerlines", "river"),
    ("cultural", "roads", "road"),
]


def main():
    crop = box(*BBOX)
    features, sources = [], []
    for group, layer, kind in LAYERS:
        stem = "ne_10m_" + layer
        url = f"https://naturalearth.s3.amazonaws.com/10m_{group}/{stem}.zip"
        with urllib.request.urlopen(url, timeout=90) as response:
            blob = response.read()
        sources.append({"url": url, "sha256": hashlib.sha256(blob).hexdigest()})
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            streams = {ext: io.BytesIO(archive.read(f"{stem}.{ext}")) for ext in ("shp", "shx", "dbf")}
            with shapefile.Reader(**streams, encodingErrors="replace") as reader:
                for row in reader.iterShapeRecords(bbox=BBOX):
                    geom = shape(row.shape.__geo_interface__).intersection(crop).simplify(.001)
                    if geom.is_empty:
                        continue
                    fields = row.record.as_dict()
                    features.append({"type": "Feature", "properties": {"kind": kind,
                                     "name": fields.get("name") or fields.get("NAME") or ""},
                                     "geometry": mapping(geom)})
    if not {"land", "road", "urban"} <= {f["properties"]["kind"] for f in features}:
        raise ValueError("missing overview layer")
    target = ROOT / "data/overview.json"
    temp = target.with_suffix(".new")
    temp.write_text(json.dumps(dict(type="FeatureCollection", bbox=BBOX, sources=sources,
                         attribution="Made with Natural Earth", features=features),
                         ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(temp, target)
    print(f"{len(features)} features, {target.stat().st_size} bytes")


if __name__ == "__main__":
    main()
