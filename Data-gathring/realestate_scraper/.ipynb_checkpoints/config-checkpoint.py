from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


PROPERTY_PATHS = {
    "flats": "flats-in",
    "independent-house": "independent-house-in",
    "residential-land": "residential-land-in",
}


@dataclass(frozen=True)
class ScrapeConfig:
    city: str = "lucknow"
    property_type: str = "flats"
    start_page: int = 1
    end_page: int = 0
    output_dir: Path = Path("output")
    delay_seconds: float = 3.0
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
        if not city or self.start_page < 1 or (self.end_page != 0 and self.end_page < self.start_page):
            raise ValueError("City and page range are invalid")
        if self.delay_seconds < 0 or self.scroll_steps < 1:
            raise ValueError("Delay must be non-negative and scroll_steps must be positive")

    def page_url(self, page: int) -> str:
        path = PROPERTY_PATHS[self.property_type]
        return f"https://www.99acres.com/{path}-{self.city}-ffid-page-{page}"

    @property
    def run_dir(self) -> Path:
        return self.output_dir / self.city / self.property_type / "runs" / self.run_id
