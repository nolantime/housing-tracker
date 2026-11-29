# Housing tracker (Zillow Research free data)

Tracks typical home values (ZHVI) and typical rents (ZORI) by ZIP code for northwest Orange County, from Zillow Research's free monthly CSVs.

## Files
- `config.json`: the area (state, county, city list), extra or excluded ZIPs, and the metrics with their download URLs.
- `fetch_zillow.py`: downloads the CSVs, keeps the matching ZIPs, and writes:
  - `data/history.csv`: every month for every tracked ZIP (metric, zip, city, month, value)
  - `data/latest_summary.csv`: latest month per ZIP with 1-month and 12-month change
  - `data/raw/YYYY-MM/`: Zillow's original rows for the tracked ZIPs from that run

## How ZIPs are picked
Every ZIP whose Zillow row says State = CA, County = Orange County and City is in the `cities` list. Add a ZIP to `extra_zips` to force it in, or to `exclude_zips` to drop it. Rent data covers fewer ZIPs than home values.

## Run it
Python 3 only, no extra packages:

    python3 fetch_zillow.py

Zillow refreshes these files around the middle of each month, so a run on the 20th picks up the new month. Each run rewrites history from Zillow's full file, so a missed month is filled in next time.

## Notes
- Zillow says download paths sometimes change. If a download fails, find the current link on https://www.zillow.com/research/data/ and update `config.json`.
- Listings, days on market and price cuts exist only at metro level, so they're not included.
- `.github/workflows/monthly.yml`: GitHub Actions job that runs the script on the 20th of each month and commits the new data. It also has a manual "Run workflow" button in the Actions tab.
