import time
from abc import ABC, abstractmethod

from bs4 import BeautifulSoup


class PageFetcher(ABC):
    @abstractmethod
    def fetch(self, url: str, page_number: int) -> str:
        """Return rendered page HTML or raise an exception."""


class SeleniumPageFetcher(PageFetcher):
    """Fetch rendered pages with undetected-chromedriver and Selenium waits."""

    def __init__(self, timeout: int = 35, scroll_steps: int = 8, headless: bool = False):
        import undetected_chromedriver as uc

        options = uc.ChromeOptions()
        options.add_argument("--window-size=1920,1080")
        options.add_argument("--disable-notifications")
        options.add_argument("--disable-blink-features=AutomationControlled")
        if headless:
            options.add_argument("--headless=new")
        self.timeout = timeout
        self.scroll_steps = scroll_steps
        self.driver = uc.Chrome(options=options)
        self.driver.set_page_load_timeout(timeout)

    def fetch(self, url: str, page_number: int) -> str:
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support import expected_conditions as EC
        from selenium.webdriver.support.ui import WebDriverWait

        self.driver.get(url)
        WebDriverWait(self.driver, self.timeout).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, 'div[class*="outerTupleWrap"]'))
        )
        for step in range(1, self.scroll_steps + 1):
            self.driver.execute_script(
                "window.scrollTo(0, document.body.scrollHeight * arguments[0]);",
                step / self.scroll_steps,
            )
            time.sleep(0.6)
        self.driver.execute_script("window.scrollTo(0, 0);")
        return self.driver.page_source

    def fetch_detail(self, url: str) -> str:
        """Load one property URL and return its rendered HTML."""
        from selenium.webdriver.support.ui import WebDriverWait

        if not url:
            raise ValueError("Listing URL is missing")
        self.driver.get(url)
        WebDriverWait(self.driver, self.timeout).until(
            lambda driver: driver.execute_script("return document.readyState") in ("interactive", "complete")
        )
        return self.driver.page_source

    def close(self) -> None:
        self.driver.quit()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()


class SavedHtmlFetcher(PageFetcher):
    """Offline fetcher useful for re-parsing archived pages."""

    def __init__(self, html_dir):
        from pathlib import Path
        self.html_dir = Path(html_dir)

    def fetch(self, url: str, page_number: int) -> str:
        candidates = [
            self.html_dir / f"page_{page_number:04d}.html",
            self.html_dir / f"page{page_number}.html",
            self.html_dir / f"lucknow_page{page_number}.html",
        ]
        path = next((candidate for candidate in candidates if candidate.exists()), candidates[0])
        return path.read_text(encoding="utf-8")


def ensure_listing_page(html: str, page_number: int) -> int:
    soup = BeautifulSoup(html, "lxml")
    cards = soup.find_all("div", class_=lambda value: value and "outerTupleWrap" in value)
    if not cards:
        title = soup.title.get_text(" ", strip=True) if soup.title else "untitled page"
        excerpt = soup.get_text(" ", strip=True)[:160]
        raise ValueError(
            f"Page {page_number} has no listing cards (title={title!r}; page starts {excerpt!r}). "
            "The site may have changed its markup or declined the request."
        )
    return len(cards)
