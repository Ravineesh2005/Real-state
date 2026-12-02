import logging
import time
from datetime import datetime

from .config import ScrapeConfig
from .fetcher import SeleniumPageFetcher, ensure_listing_page
from .parser import ListingParser
from .storage import RunStorage

logger = logging.getLogger(__name__)


class ScrapePipeline:
    """Coordinate page fetching, raw extraction, and output."""

    def __init__(self, config: ScrapeConfig, fetcher=None, parser=None, storage=None):
        self.config = config
        self.fetcher = fetcher
        self.parser = parser or ListingParser()
        self.storage = storage or RunStorage(config.run_dir)

    def run(self) -> list[dict]:
        owns_fetcher = self.fetcher is None
        fetcher = self.fetcher or SeleniumPageFetcher(
            timeout=self.config.page_timeout_seconds,
            scroll_steps=self.config.scroll_steps,
            headless=self.config.headless,
        )
        rows, pages = [], []
        run_started = datetime.now().astimezone().isoformat(timespec="seconds")
        target_end_page = self.config.end_page or None
        page = self.config.start_page
        try:
            while target_end_page is None or page <= target_end_page:
                url = self.config.page_url(page)
                result = {"page": page, "url": url, "status": "ok", "cards": 0, "fetched_at": ""}
                try:
                    html = fetcher.fetch(url, page)
                    result["cards"] = ensure_listing_page(html, page)
                    result["fetched_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
                    if target_end_page is None:
                        target_end_page = self.parser.discover_total_pages(html)
                        if target_end_page is None:
                            target_end_page = page
                            logger.warning("Pagination count not found; processing page %s only", page)
                        else:
                            logger.info("Discovered %s result pages", target_end_page)
                    self.storage.save_html(page, html)
                    page_rows = self.parser.parse_page(html, page)
                    for index, row in enumerate(page_rows):
                        detail_fields = self.parser.parse_detail_page("")
                        detail_fetcher = getattr(fetcher, "fetch_detail", None)
                        if callable(detail_fetcher):
                            try:
                                detail_html = detail_fetcher(row.get("listing_url"))
                                detail_fields = self.parser.parse_detail_page(detail_html)
                            except Exception as exc:
                                logger.warning("Detail page failed for %s: %s", row.get("listing_url"), exc)
                            if index + 1 < len(page_rows) and self.config.detail_delay_seconds:
                                time.sleep(self.config.detail_delay_seconds)
                        # Keep card values when a detail page does not expose that value.
                        for key, value in detail_fields.items():
                            if value is not None or key not in row or row.get(key) is None:
                                row[key] = value
                        row["transaction_type"] = self.config.transaction_type
                        row["property_type_filter"] = self.config.property_type_filter
                        row["city"] = self.config.city
                        row["page_number"] = page
                        row["scraped_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
                        rows.append(row)
                    logger.info("Page %s: archived and captured %s cards", page, result["cards"])
                except Exception as exc:
                    result.update(status="error", error=f"{type(exc).__name__}: {exc}")
                    logger.exception("Page %s failed", page)
                    if target_end_page is None:
                        target_end_page = page
                pages.append(result)
                has_next_page = target_end_page is None or page < target_end_page
                pages_completed = len(pages)
                if has_next_page:
                    if pages_completed % self.config.cooldown_every_pages == 0:
                        logger.info("Completed %s pages; cooling down for %s seconds", pages_completed, self.config.cooldown_seconds)
                        time.sleep(self.config.cooldown_seconds)
                    else:
                        time.sleep(self.config.delay_seconds)
                page += 1
        finally:
            if owns_fetcher and hasattr(fetcher, "close"):
                fetcher.close()

        run_config = {
            "city": self.config.city,
            "property_type": self.config.property_type,
            "property_type_filter": self.config.property_type_filter,
            "transaction_type": self.config.transaction_type,
            "start_page": self.config.start_page,
            "requested_end_page": self.config.end_page or "auto",
            "delay_seconds": self.config.delay_seconds,
            "detail_delay_seconds": self.config.detail_delay_seconds,
            "cooldown_every_pages": self.config.cooldown_every_pages,
            "cooldown_seconds": self.config.cooldown_seconds,
            "last_page_attempted": pages[-1]["page"] if pages else None,
            "started_at": run_started,
            "finished_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "source": "99acres.com",
        }
        self.storage.save_results(rows, pages, run_config)
        logger.info("Saved %s listings under %s", len(rows), self.config.run_dir)
        return rows
