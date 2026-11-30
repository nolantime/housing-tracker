#!/usr/bin/env python3
"""Writes docs/zips.geojson: the boundary of every ZIP in docs/data.json, for
the map on the chart page. Run it again only after adding ZIPs to the tracker.

Shapes are Census ZIP Code Tabulation Areas (2010), from the
OpenDataDE/State-zip-code-GeoJSON collection on GitHub (about 70 MB download).

Usage:
    python3 make_zip_map.py               # download the California file
    python3 make_zip_map.py --source X    # use an already-downloaded copy
"""

import argparse
import json
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = ("https://raw.githubusercontent.com/OpenDataDE/State-zip-code-GeoJSON/"
       "master/ca_california_zip_codes_geo.min.json")


def simplify(coords):
    """Round to 4 decimals (about 10 m) and drop repeated points."""
    if isinstance(coords[0][0], list):
        return [simplify(c) for c in coords]
    out = []
    for x, y in coords:
        p = [round(x, 4), round(y, 4)]
        if not out or p != out[-1]:
            out.append(p)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", help="local copy of the California ZCTA GeoJSON")
    args = ap.parse_args()

    zips = {s["zip"] for s in json.loads((HERE / "docs" / "data.json").read_text())["series"]}
    if args.source:
        src = json.loads(Path(args.source).read_text(encoding="utf-8"))
    else:
        req = urllib.request.Request(URL, headers={"User-Agent": "housing-tracker/1.0"})
        with urllib.request.urlopen(req, timeout=300) as resp:
            src = json.load(resp)

    features = []
    for f in src["features"]:
        z = f["properties"].get("ZCTA5CE10")
        if z in zips:
            g = f["geometry"]
            features.append({"type": "Feature", "properties": {"zip": z},
                             "geometry": {"type": g["type"], "coordinates": simplify(g["coordinates"])}})
    missing = sorted(zips - {f["properties"]["zip"] for f in features})
    out = HERE / "docs" / "zips.geojson"
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": sorted(features, key=lambda f: f["properties"]["zip"])},
                  f, separators=(",", ":"))
    print(f"Wrote {out}: {len(features)} ZIPs" + (f", no shape for {', '.join(missing)}" if missing else ""))


if __name__ == "__main__":
    main()
