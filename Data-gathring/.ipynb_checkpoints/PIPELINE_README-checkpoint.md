# Modular real-estate scraping pipeline

This pipeline collects rendered 99acres listing pages, archives each HTML page, extracts listing-card fields and property image URLs, normalizes prices/areas/BHK, removes duplicate listing URLs, and writes CSV plus run metadata and a summary report. The live Lucknow page inspected for this implementation had 137 pages; the default run discovers the current last page instead of relying on that count.

## Setup

From `Data-gathring`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Chrome must be installed. Selenium Manager selects a matching driver on the first run. The source site can change its markup or decline automated requests; a page without listing cards is recorded as an error rather than treated as a successful empty scrape.

## Run

All currently available pages, visible browser (default):

```powershell
python -m realestate_scraper.cli --city lucknow --property-type flats
```

Multiple pages or another supported category:

```powershell
python -m realestate_scraper.cli --city lucknow --property-type flats --start-page 1 --end-page 70 --delay 4
python -m realestate_scraper.cli --city gurgaon --property-type residential-land --start-page 1 --end-page 5 --headless
```

Supported categories are `flats`, `independent-house`, and `residential-land`. Use modest page ranges and delays. The browser is visible by default so you can see when the site presents a consent, login, or access page.

## Output

Each run writes to a unique timestamped folder under `output/<city>/<property-type>/runs/`:

- `raw-html/page_0001.html` and so on
- `listings.csv` (UTF-8 with BOM for spreadsheet compatibility)
- `pages.json` with per-page status and card counts
- `run.json` with run parameters and timestamps
- `report.txt` with row counts and parsing coverage

`image_urls` is a JSON array of listing-media URLs found inside each rendered listing card; `primary_image_url` contains the first one found. `video_urls` captures embedded card videos, `gallery_image_count` captures the site's displayed gallery count when available, and `image_count` counts actual image URLs found in the card markup. Decorative interface icons are filtered out. Some cards use video or lazy-loaded galleries, so this is the media available in the rendered search card, not a promise of every image on the property detail page.

## Design

- `config.py`: validated run configuration and URL construction
- `fetcher.py`: replaceable page-fetching interface and Selenium implementation
- `parser.py`: HTML-to-record parsing and value normalization
- `storage.py`: HTML, CSV, metadata, and report persistence
- `pipeline.py`: orchestration, error isolation per page, and deduplication
- `cli.py`: command-line entry point

The fetcher and storage are injectable into `ScrapePipeline`, allowing an offline replay adapter, alternate source, or database export without changing parsing and orchestration logic. This version captures every result page and all fields/media exposed in its listing cards; it does not open every individual property detail page.
