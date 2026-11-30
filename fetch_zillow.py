#!/usr/bin/env python3
"""Monthly housing tracker: pulls Zillow Research's free ZIP-level CSVs,
keeps the ZIPs in config.json, and writes a long-format history plus a
latest-month summary.

Usage:
    python3 fetch_zillow.py                 # download from Zillow
    python3 fetch_zillow.py --source-dir X  # read already-downloaded CSVs from X
                                            # (files named <metric>.csv, e.g. home_value.csv)

Uses only the Python standard library. Zillow updates these files monthly
(around mid-month) and warns that download paths can change; if a download
fails, check https://www.zillow.com/research/data/ and update the URL in
config.json.
"""

import argparse
import csv
import io
import json
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATE_COL = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def load_config(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def read_source(metric, url, source_dir):
    if source_dir:
        return (Path(source_dir) / f"{metric}.csv").read_text(encoding="utf-8")
    req = urllib.request.Request(url, headers={"User-Agent": "housing-tracker/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read().decode("utf-8")


def wanted(row, cfg):
    zip_code = (row.get("RegionName") or "").zfill(5)
    if zip_code in cfg.get("exclude_zips", []):
        return False
    if zip_code in cfg.get("extra_zips", []) or zip_code in cfg.get("zip_aliases", {}):
        return True
    return (
        row.get("State") == cfg["state"]
        and row.get("CountyName") == cfg["county"]
        and row.get("City") in set(cfg["cities"])
    )


def save_snapshot(path, text, cfg):
    """Keep this month's Zillow rows for the tracked ZIPs only (the full
    national file is over 100 MB, too big for GitHub)."""
    reader = csv.DictReader(io.StringIO(text))
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=reader.fieldnames)
        w.writeheader()
        w.writerows(r for r in reader if wanted(r, cfg))


def to_long(metric, text, cfg):
    reader = csv.DictReader(io.StringIO(text))
    date_cols = [c for c in reader.fieldnames if DATE_COL.match(c)]
    out = []
    for row in reader:
        if not wanted(row, cfg):
            continue
        zip_code = row["RegionName"].zfill(5)
        # Zillow files some communities under a neighbouring city (e.g. Midway
        # City under Westminster); zip_aliases gives them their own name.
        city = cfg.get("zip_aliases", {}).get(zip_code) or row.get("City", "")
        for d in date_cols:
            v = row[d].strip()
            if v:
                out.append({
                    "metric": metric,
                    "zip": zip_code,
                    "city": city,
                    "month": d[:7],
                    "value": round(float(v), 2),
                })
    return out


def pct(new, old):
    return round((new / old - 1) * 100, 1) if old else ""


def summarize(rows):
    by_key = {}
    for r in rows:
        by_key.setdefault((r["metric"], r["zip"], r["city"]), {})[r["month"]] = r["value"]
    summary = []
    for (metric, zip_code, city), series in sorted(by_key.items()):
        months = sorted(series)
        last = months[-1]
        y, m = int(last[:4]), int(last[5:])
        prev_m = f"{y if m > 1 else y - 1}-{(m - 1) or 12:02d}"
        prev_y = f"{y - 1}-{m:02d}"
        latest = series[last]
        summary.append({
            "metric": metric,
            "zip": zip_code,
            "city": city,
            "latest_month": last,
            "value": latest,
            "change_1m_pct": pct(latest, series.get(prev_m)),
            "change_12m_pct": pct(latest, series.get(prev_y)),
        })
    return summary


def read_history(path):
    """Existing history rows, used to keep a metric whose download failed."""
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return [dict(r, value=float(r["value"])) for r in csv.DictReader(f)]


def month_index(month):
    y, m = map(int, month.split("-"))
    return y * 12 + m - 1


def write_site_data(path, rows, cfg):
    """Compact JSON for the chart page: one series per metric and ZIP, with
    monthly values from "start" onward (null where Zillow has a gap)."""
    grouped = {}
    for r in rows:
        grouped.setdefault((r["metric"], r["zip"]), []).append(r)
    series = []
    for (metric, zip_code), rs in sorted(grouped.items()):
        rs.sort(key=lambda r: r["month"])
        first = month_index(rs[0]["month"])
        values = [None] * (month_index(rs[-1]["month"]) - first + 1)
        for r in rs:
            values[month_index(r["month"]) - first] = r["value"]
        series.append({"metric": metric, "zip": zip_code, "city": rs[-1]["city"],
                       "start": rs[0]["month"], "values": values})
    payload = {
        "updated": date.today().isoformat(),
        "metrics": {k: v.get("label", k) for k, v in cfg["metrics"].items() if v.get("enabled", True)},
        "series": series,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, separators=(",", ":"))


def write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(HERE / "config.json"))
    ap.add_argument("--source-dir", help="read <metric>.csv files from here instead of downloading")
    args = ap.parse_args()

    cfg = load_config(args.config)
    out_dir = HERE / cfg.get("output_dir", "data")
    stamp = date.today().strftime("%Y-%m")

    all_rows, failed, optional_failed = [], [], []
    for metric, m in cfg["metrics"].items():
        if not m.get("enabled", True):
            continue
        try:
            text = read_source(metric, m["url"], args.source_dir)
        except Exception as e:  # keep going so one bad URL doesn't stop the run
            (optional_failed if m.get("optional") else failed).append(f"{metric}: {e}")
            continue
        rows = to_long(metric, text, cfg)
        if not rows:  # e.g. Zillow served an error page or changed the format
            (optional_failed if m.get("optional") else failed).append(f"{metric}: no matching rows in download")
            continue
        save_snapshot(out_dir / "raw" / stamp / f"{metric}.csv", text, cfg)
        print(f"{metric}: {len({r['zip'] for r in rows})} ZIPs, {len(rows)} monthly values")
        all_rows.extend(rows)

    # Never let a failed download wipe that metric's history: carry the
    # previously saved rows forward instead.
    if failed or optional_failed:
        got = {r["metric"] for r in all_rows}
        kept = [r for r in read_history(out_dir / "history.csv") if r["metric"] not in got]
        if kept:
            print(f"Keeping {len(kept)} saved values for failed metrics")
        all_rows.extend(kept)

    if all_rows:
        write_csv(out_dir / "history.csv", all_rows, ["metric", "zip", "city", "month", "value"])
        write_csv(out_dir / "latest_summary.csv", summarize(all_rows),
                  ["metric", "zip", "city", "latest_month", "value", "change_1m_pct", "change_12m_pct"])
        site = HERE / cfg.get("site_data", "docs/data.json")
        write_site_data(site, all_rows, cfg)
        print(f"Wrote {out_dir / 'history.csv'}, {out_dir / 'latest_summary.csv'} and {site}")

    if optional_failed:
        print("Optional metrics not updated:\n  " + "\n  ".join(optional_failed), file=sys.stderr)
    if failed:
        print("Failed:\n  " + "\n  ".join(failed), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
