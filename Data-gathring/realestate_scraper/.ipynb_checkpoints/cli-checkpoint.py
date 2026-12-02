import argparse
import logging
from pathlib import Path

from .config import PROPERTY_PATHS, ScrapeConfig
from .pipeline import ScrapePipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Collect, parse, and export 99acres listings.")
    parser.add_argument("--city", default="lucknow", help="City slug or name (default: lucknow)")
    parser.add_argument("--property-type", choices=PROPERTY_PATHS, default="flats")
    parser.add_argument("--start-page", type=int, default=1)
    parser.add_argument("--end-page", type=int, default=0, help="Last page; 0 discovers the site's last page")
    parser.add_argument("--output-dir", type=Path, default=Path("output"))
    parser.add_argument("--delay", type=float, default=3.0, help="Seconds between pages")
    parser.add_argument("--timeout", type=int, default=35)
    parser.add_argument("--scroll-steps", type=int, default=8)
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    try:
        config = ScrapeConfig(
            city=args.city,
            property_type=args.property_type,
            start_page=args.start_page,
            end_page=args.end_page,
            output_dir=args.output_dir,
            delay_seconds=args.delay,
            page_timeout_seconds=args.timeout,
            scroll_steps=args.scroll_steps,
            headless=args.headless,
        )
        rows = ScrapePipeline(config).run()
    except Exception as exc:
        logging.getLogger(__name__).error("Pipeline failed: %s", exc)
        return 1
    print(f"Finished: {len(rows)} unique listings. Output: {config.run_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
