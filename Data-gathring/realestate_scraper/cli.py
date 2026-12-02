import argparse
import logging
from dataclasses import replace
from pathlib import Path

from .config import PROPERTY_FILTER_PATHS, PROPERTY_PATHS, ScrapeConfig
from .pipeline import ScrapePipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Scrape raw 99acres listing-card data.")
    parser.add_argument("--city", default="lucknow", help="City slug or name (default: lucknow)")
    parser.add_argument("--property-type", choices=PROPERTY_PATHS, default="flats")
    parser.add_argument("--transaction-type", choices=("sale", "rent"), default="sale")
    parser.add_argument("--start-page", type=int, default=1)
    parser.add_argument("--end-page", type=int, default=0, help="Last page; 0 discovers the site's last page")
    parser.add_argument("--output-dir", type=Path, default=Path("output"))
    parser.add_argument("--property-filter", choices=PROPERTY_FILTER_PATHS, default="Residential Apartment")
    parser.add_argument("--all-property-filters", action="store_true", help="Run all five property filters sequentially")
    parser.add_argument("--delay", type=float, default=10.0, help="Seconds between result pages")
    parser.add_argument("--detail-delay", type=float, default=1.0, help="Seconds between property detail pages")
    parser.add_argument("--cooldown-every-pages", type=int, default=10)
    parser.add_argument("--cooldown-seconds", type=float, default=60.0)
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
            transaction_type=args.transaction_type,
            property_type_filter=args.property_filter,
            start_page=args.start_page,
            end_page=args.end_page,
            output_dir=args.output_dir,
            delay_seconds=args.delay,
            detail_delay_seconds=args.detail_delay,
            cooldown_every_pages=args.cooldown_every_pages,
            cooldown_seconds=args.cooldown_seconds,
            page_timeout_seconds=args.timeout,
            scroll_steps=args.scroll_steps,
            headless=args.headless,
        )
        filters = PROPERTY_FILTER_PATHS if args.all_property_filters else [args.property_filter]
        rows = []
        run_dirs = []
        for property_filter in filters:
            filter_slug = property_filter.lower().replace("/", "-").replace(" ", "-")
            filter_config = replace(
                config,
                property_type_filter=property_filter,
                run_id=f"{config.run_id}_{filter_slug}",
            )
            rows.extend(ScrapePipeline(filter_config).run())
            run_dirs.append(filter_config.run_dir)
    except Exception as exc:
        logging.getLogger(__name__).error("Pipeline failed: %s", exc)
        return 1
    print(f"Finished: captured {len(rows)} listings across {len(run_dirs)} run(s).")
    for run_dir in run_dirs:
        print(f"Output: {run_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
