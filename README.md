# Housing tracker (Zillow Research free data)

Tracks typical home values (ZHVI) and typical rents (ZORI) by ZIP code for northwest Orange County, from Zillow Research's free monthly CSVs.

## Files
- `config.json`: the area (state, county, city list), ZIP aliases, extra or excluded ZIPs, and the metrics with their download URLs.
- `fetch_zillow.py`: downloads the CSVs, keeps the matching ZIPs, and writes:
  - `data/history.csv`: every month for every tracked ZIP (metric, zip, city, month, value)
  - `data/latest_summary.csv`: latest month per ZIP with 1-month and 12-month change
  - `data/raw/YYYY-MM/`: Zillow's original rows for the tracked ZIPs from that run
  - `docs/data.json`: the same history in a compact form for the chart page
- `make_commute.py`: writes `docs/commute.json`, the distance and no-traffic drive time from the middle of each ZIP to Santa Monica (OpenStreetMap routing via the public OSRM server). The monthly job runs it too.
- `docs/index.html`: the house-hunting page (see below).

## History
Each run keeps every month Zillow publishes, not just the latest: home values go back to 2000 and rents to 2015 (rent starts later for a few ZIPs). If a download fails, that metric's saved history is kept as it was and the run exits with an error, so nothing is lost.

## How ZIPs are picked
Every ZIP whose Zillow row says State = CA, County = Orange County and City is in the `cities` list, plus every ZIP in `zip_aliases`. Zillow files some communities under a neighbouring city (Midway City 92655 under Westminster, Sunset Beach 90742 under Huntington Beach), so `zip_aliases` tracks them by ZIP and shows them under their own name. Add a ZIP to `extra_zips` to force it in, or to `exclude_zips` to drop it. Rent data covers fewer ZIPs than home values.

## Run it
Python 3 only, no extra packages:

    python3 fetch_zillow.py

Zillow refreshes these files around the middle of each month, so a run on the 20th picks up the new month. Each run rewrites history from Zillow's full file, so a missed month is filled in next time.

## House-hunting page
`docs/index.html` is built around one search: a 2+ bedroom home with a private garage, buying or renting, with a commute to Santa Monica.

- Pick a city or ZIP from the list, the table or the map, and the map zooms to that area with its streets showing. The address bar keeps the choice (for example `#92648`), so a link opens the same view.
- Each ZIP shows the typical 2-bedroom value (Zillow ZHVI by bedroom count), typical rent, a monthly cost to own versus rent with editable loan assumptions, the commute, and listing searches already set to 2+ bedrooms with a garage or parking filter.
- Zillow's data can't tell whether a home has a garage, and its ZIP rents aren't split by bedroom count. The page says so where it matters.
- 2- and 3-bedroom values are marked `optional` in `config.json`, so if Zillow moves those files the monthly job still updates everything else.

The map's ZIP outlines live in `docs/zips.geojson` (Census ZIP Code Tabulation Areas). After adding ZIPs to the tracker, run `python3 make_zip_map.py` once to add their outlines.

To publish it with GitHub Pages: Settings → Pages → Build and deployment → Deploy from a branch → `main`, folder `/docs`. It will be at `https://<user>.github.io/housing-tracker/`.

To preview locally: `cd docs && python3 -m http.server`, then open http://localhost:8000.

## Notes
- Zillow says download paths sometimes change. If a download fails, find the current link on https://www.zillow.com/research/data/ and update `config.json`.
- Listings, days on market and price cuts exist only at metro level, so they're not included.
- `.github/workflows/monthly.yml`: GitHub Actions job that runs the script on the 20th of each month and commits the new data. It also has a manual "Run workflow" button in the Actions tab.
