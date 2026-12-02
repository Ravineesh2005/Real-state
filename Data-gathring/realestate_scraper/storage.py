import csv
import json
import os
from datetime import datetime
from pathlib import Path


class RunStorage:
    """Save page archives, raw listing rows, and run metadata."""

    FIELDS = [
        "transaction_type", "property_type_filter", "city", "page_number", "scraped_at",
        "listing_url", "listing_id", "title", "project_or_society_name", "locality", "address",
        "price_or_rent", "price_period", "deposit", "area_value", "area_unit", "area_type",
        "price_per_sqft", "configuration", "bedrooms", "bathrooms", "balconies",
        "floor_number", "total_floors", "facing", "furnishing", "property_age",
        "possession_or_availability_date", "available_for", "description", "seller_type",
        "seller_name_if_visible", "posted_date_or_age", "rera_details", "listing_status",
        "card_text", "detail_page_text",
    ]

    def __init__(self, run_dir: Path):
        self.run_dir = Path(run_dir)
        self.raw_dir = self.run_dir / "raw-html"
        self.raw_dir.mkdir(parents=True, exist_ok=True)

    def save_html(self, page_number: int, html: str) -> Path:
        path = self.raw_dir / f"page_{page_number:04d}.html"
        self._atomic_write(path, html)
        return path

    def save_results(self, rows: list[dict], pages: list[dict], run_info: dict) -> None:
        csv_path = self.run_dir / "listings.csv"
        temp_path = csv_path.with_suffix(".csv.tmp")
        with temp_path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=self.FIELDS, extrasaction="ignore")
            writer.writeheader()
            for row in rows:
                writer.writerow({key: ("null" if row.get(key) is None else row.get(key)) for key in self.FIELDS})
        os.replace(temp_path, csv_path)

        self._write_json(self.run_dir / "pages.json", pages)
        self._write_json(self.run_dir / "run.json", run_info)
        self._atomic_write(self.run_dir / "report.txt", self._make_report(rows, pages))

    @staticmethod
    def _make_report(rows: list[dict], pages: list[dict]) -> str:
        failures = [str(page["page"]) for page in pages if page.get("status") != "ok"]
        lines = [
            "Real estate scrape run",
            f"Generated: {datetime.now().astimezone().isoformat(timespec='seconds')}",
            f"Pages attempted: {len(pages)}",
            f"Pages successful: {len(pages) - len(failures)}",
            f"Listing cards captured: {len(rows)}",
            f"Failed pages: {', '.join(failures) if failures else 'none'}",
        ]
        return "\n".join(lines) + "\n"

    @staticmethod
    def _atomic_write(path: Path, content: str) -> None:
        temp_path = path.with_suffix(path.suffix + ".tmp")
        temp_path.write_text(content, encoding="utf-8")
        os.replace(temp_path, path)

    def _write_json(self, path: Path, data) -> None:
        content = json.dumps(data, ensure_ascii=False, indent=2, default=str)
        self._atomic_write(path, content)
