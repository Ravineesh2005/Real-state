from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


PROPERTY_PATHS = {
    "flats": "flats-in",
    "independent-house": "independent-house-in",
    "residential-land": "residential-land-in",
}

PROPERTY_FILTER_PATHS = {
    "Residential Apartment": {"sale": "flats-in", "rent": "flats-for-rent-in"},
    "Independent House/Villa": {"sale": "independent-house-in", "rent": "independent-house-for-rent-in"},
    "Builder Floor": {"sale": "builder-floor-in", "rent": "builder-floor-for-rent-in"},
    "1 RK/Studio Apartment": {"sale": "1-rk-studio-apartment-in", "rent": "1-rk-studio-apartment-for-rent-in"},
    "Serviced Apartments": {"sale": "serviced-apartments-in", "rent": "serviced-apartments-for-rent-in"},
}


@dataclass(frozen=True)
class ScrapeConfig:
    city: str = "lucknow"
    property_type: str = "flats"
    transaction_type: str = "sale"
    property_type_filter: str = "Residential Apartment"
    start_page: int = 1
    end_page: int = 0
    output_dir: Path = Path("output")
    delay_seconds: float = 10.0
    detail_delay_seconds: float = 1.0
    cooldown_every_pages: int = 10
    cooldown_seconds: float = 60.0
    page_timeout_seconds: int = 35
    scroll_steps: int = 8
    headless: bool = False
    run_id: str = field(default_factory=lambda: datetime.now().strftime("%Y%m%d_%H%M%S"))

    def __post_init__(self):
        city = self.city.strip().lower().replace(" ", "-")
        object.__setattr__(self, "city", city)
        if self.property_type not in PROPERTY_PATHS:
            choices = ", ".join(PROPERTY_PATHS)
            raise ValueError(f"Unsupported property type {self.property_type!r}. Choose: {choices}")
        if self.transaction_type not in {"sale", "rent"}:
            raise ValueError("transaction_type must be 'sale' or 'rent'")
        if self.property_type_filter not in PROPERTY_FILTER_PATHS:
            raise ValueError(f"Unsupported property filter: {self.property_type_filter!r}")
        if not city or self.start_page < 1 or (self.end_page != 0 and self.end_page < self.start_page):
            raise ValueError("City and page range are invalid")
        if (self.delay_seconds < 0 or self.detail_delay_seconds < 0 or self.cooldown_seconds < 0
                or self.cooldown_every_pages < 1 or self.scroll_steps < 1):
            raise ValueError("Delays must be non-negative and page intervals/scroll_steps must be positive")

    def page_url(self, page: int) -> str:
        path = PROPERTY_FILTER_PATHS[self.property_type_filter][self.transaction_type]
        return f"https://www.99acres.com/{path}-{self.city}-ffid-page-{page}"

    @property
    def run_dir(self) -> Path:
        filter_slug = self.property_type_filter.lower().replace("/", "-").replace(" ", "-")
        return self.output_dir / self.city / self.transaction_type / filter_slug / "runs" / self.run_id
