#!/usr/bin/env python3
"""Writes docs/commute.json: distance and no-traffic drive time from the
middle of each tracked ZIP to the commute destination in config.json
(default: Santa Monica).

Road distance and time come from the public OSRM demo router
(router.project-osrm.org, OpenStreetMap data). That is free-flow time with
no traffic, so the page labels it that way and links to a live route. If
the router can't be reached, the straight-line distance is still written and
any road numbers saved earlier are kept.

Usage:
    python3 make_commute.py
"""

import json
import math
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OSRM = "https://router.project-osrm.org/route/v1/driving/{a},{b};{c},{d}?overview=false"


def ring_centroid(ring):
    """Area-weighted centroid and absolute area of one polygon ring."""
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
        k = x0 * y1 - x1 * y0
        a += k
        cx += (x0 + x1) * k
        cy += (y0 + y1) * k
    if not a:
        return ring[0][0], ring[0][1], 0.0
    return cx / (3 * a), cy / (3 * a), abs(a / 2)


def zip_center(geom):
    """Centroid of the largest piece (a ZIP can have small islands)."""
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    best = max((ring_centroid(p[0]) for p in polys), key=lambda c: c[2])
    return round(best[1], 5), round(best[0], 5)  # lat, lng


def miles(lat1, lng1, lat2, lng2):
    r = 3958.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def route(lat, lng, dest):
    url = OSRM.format(a=lng, b=lat, c=dest["lng"], d=dest["lat"])
    req = urllib.request.Request(url, headers={"User-Agent": "housing-tracker/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        r = json.load(resp)["routes"][0]
    return round(r["distance"] / 1609.344, 1), round(r["duration"] / 60)


def main():
    cfg = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
    dest = cfg.get("commute_to", {"name": "Santa Monica", "lat": 34.0158, "lng": -118.4946})
    shapes = json.loads((HERE / "docs" / "zips.geojson").read_text(encoding="utf-8"))
    out_path = HERE / "docs" / "commute.json"
    old = json.loads(out_path.read_text()).get("zips", {}) if out_path.exists() else {}

    zips, routed = {}, 0
    for f in shapes["features"]:
        z = f["properties"]["zip"]
        lat, lng = zip_center(f["geometry"])
        row = {"lat": lat, "lng": lng, "crow_mi": round(miles(lat, lng, dest["lat"], dest["lng"]), 1)}
        try:
            row["road_mi"], row["drive_min"] = route(lat, lng, dest)
            routed += 1
            time.sleep(1)  # the demo router asks for at most one request a second
        except Exception as e:
            print(f"{z}: no route ({e}); keeping earlier road numbers if any")
            for k in ("road_mi", "drive_min"):
                if k in old.get(z, {}):
                    row[k] = old[z][k]
        zips[z] = row

    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump({"destination": dest, "source": "OSRM (OpenStreetMap), no traffic", "zips": zips},
                  fh, separators=(",", ":"))
    print(f"Wrote {out_path}: {len(zips)} ZIPs, {routed} routed")


if __name__ == "__main__":
    main()
