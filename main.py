#!/usr/bin/env python3
"""Entry point for the Web Scraper & Data Analyzer CLI.

Usage:
    python main.py --source quotes --pages 5 --output data/quotes.csv
    python main.py --source news --pages 3 --output data/news.csv
    python main.py --report --input data/quotes.csv

    del data\quotes.csv

Links:
    for quote -> quotes.toscrape.com
    for news -> news.ycombinator.com (Hacker news)
"""

import argparse
import logging
import sys

from scraper.fetcher import fetch_page, FetchError
from scraper.parser import get_parser
from scraper.storage import CSVStorage, StorageError
from scraper.analytics import generate_report, print_report, AnalyticsError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def build_parser():
    parser = argparse.ArgumentParser(
        prog="scraper",
        description="Scrape public websites for quotes/headlines, store as CSV, and analyze with pandas.",
    )
    parser.add_argument("--source", choices=["quotes", "news"], help="Source to scrape")
    parser.add_argument("--pages", type=int, default=1, help="Number of pages to scrape (default: 1)")
    parser.add_argument("--output", help="Output CSV path (required with --source)")
    parser.add_argument("--report", action="store_true", help="Generate an analytics report instead of scraping")
    parser.add_argument("--input", help="Input CSV path (required with --report)")
    return parser


def validate_args(parser, args):
    if args.report and not args.input:
        parser.error("--report requires --input")
    if args.source and not args.output:
        parser.error("--source requires --output")
    if not args.report and not args.source:
        parser.error("either --source (to scrape) or --report (to analyze) is required")


def run_scrape(args):
    parser_obj = get_parser(args.source)
    storage = CSVStorage()

    total_written = 0
    for page_num in range(1, args.pages + 1):
        url = parser_obj.page_url(page_num)
        try:
            html = fetch_page(url)
        except FetchError as e:
            logger.error("Skipping page %d: %s", page_num, e)
            continue

        records = parser_obj.parse(html)
        if not records:
            logger.warning("No records found on page %d (%s) — stopping early", page_num, url)
            break

        try:
            written = storage.append_records(records, args.output)
        except StorageError as e:
            logger.error("Failed to write page %d: %s", page_num, e)
            continue

        total_written += written
        logger.info("Page %d: parsed %d record(s), wrote %d new", page_num, len(records), written)

    print(f"\nDone. {total_written} new record(s) saved to {args.output}")


def run_report(args):
    report = generate_report(args.input)
    print_report(report, source_label=args.input)


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    validate_args(parser, args)

    try:
        if args.report:
            run_report(args)
        else:
            run_scrape(args)
    except (FetchError, StorageError, AnalyticsError, ValueError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nCancelled.")
        sys.exit(1)


if __name__ == "__main__":
    main()
