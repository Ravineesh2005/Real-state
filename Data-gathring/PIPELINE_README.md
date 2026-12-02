# 99acres listing scraper

The scraper collects listing cards and then visits each listing URL to capture available detail-page text. It supports sale and rent searches, preserves source wording, and does not clean or deduplicate records. Property image URLs are not written to the output.

## Setup

From `Data-gathring`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Chrome must be installed. Selenium launches Chrome through `undetected-chromedriver`.

## Run

```powershell
python -m realestate_scraper.cli --city lucknow --property-type flats --transaction-type rent --start-page 1 --end-page 5
```

Supported property types: `flats`, `independent-house`, `residential-land`. Transaction types: `sale`, `rent`.

## Controls

- `--city`: city name or slug, default `lucknow`.
- `--property-type`: category, default `flats`.
- `--transaction-type`: `sale` or `rent`, default `sale`.
- `--start-page` / `--end-page`: page range; end page `0` discovers the last page.
- `--delay`: pause between result pages, default 3 seconds.
- `--detail-delay`: pause between property detail requests, default 1 second.
- `--timeout`: Selenium wait timeout, default 35 seconds.
- `--scroll-steps`: gradual result-page scroll count, default 8.
- `--headless`: hide Chrome; default is visible.
- `--output-dir`: output root, default `output`.
- `--verbose`: enable debug logging.

## Output and missing values

Each run is saved to `output/<city>/<transaction-type>/<property-type>/runs/<run_id>/` with the rendered result-page HTML, `listings.csv`, page status, run settings, and a report. The CSV retains the listing URL and raw detail-page text along with available structured fields such as price/rent, configuration, area, furnishing, availability, floor, seller, posting date, and RERA. Image URLs are omitted. A missing or failed field is written as the literal `null`; detail-page errors are logged and do not stop remaining records.

Archived HTML can be re-parsed for card fields using `SavedHtmlFetcher`; offline archives do not include property detail pages, so detail fields are null unless a browser fetcher is used.
