# Web Scraper & Data Analyzer

A Python tool that scrapes quotes or news headlines from public websites,
stores the results in append-only CSV files, and generates analytics
reports using `pandas`. Built to demonstrate real-world data collection
(HTTP requests, HTML parsing, rate limiting, error handling) alongside
data analysis.

## Features

- Scrapes two source types: quotes (with author + tags) or news headlines (with rank + link)
- Polite scraping: per-request delay, configurable timeout, exponential backoff on failure
- Each run appends a timestamped batch to CSV — historical data accumulates across runs
- Automatic deduplication using a content hash, so re-running a scrape never creates duplicate rows
- Malformed HTML rows, connection timeouts, and HTTP errors are caught and logged, not crashed on
- `pandas`-powered analytics report: record counts, top authors/tags by frequency, longest/shortest
  text, word-frequency summary, and per-run breakdowns
- Full unit test coverage using mock HTML fixtures (no live network calls needed to run tests)

## Project Structure

```
web-scraper/
├── main.py                    # Entry point / CLI wiring
├── requirements.txt
├── README.md
├── data/                       # Output CSVs land here (.gitkeep tracks the empty dir)
│   └── .gitkeep
├── scraper/
│   ├── __init__.py
│   ├── fetcher.py               # HTTP requests, retries, backoff, rate limiting
│   ├── parser.py                 # QuotesParser / NewsParser (BeautifulSoup)
│   ├── storage.py                 # CSVStorage: append + dedup
│   └── analytics.py                # pandas-based report generation
└── tests/
    ├── __init__.py
    ├── test_parser.py               # mock HTML fixtures
    └── test_analytics.py             # fixture CSV tests
```

## Installation

```bash
cd web-scraper
pip install -r requirements.txt
```

Requires Python 3.8+.

## Usage

### Scrape quotes

```bash
python main.py --source quotes --pages 5 --output data/quotes.csv
```

```
10:41:52 [INFO] Fetched https://quotes.toscrape.com/page/1/ (status 200, attempt 1)
10:41:52 [INFO] Page 1: parsed 10 record(s), wrote 10 new
...
Done. 50 new record(s) saved to data/quotes.csv
```

### Scrape news headlines

```bash
python main.py --source news --pages 3 --output data/news.csv
```

Each story is captured with its headline, link, front-page rank, **points**,
and **comment count** — pulled from Hacker News' subtext line beneath each
story (e.g. "142 points" / "87 comments"). Stories with no score yet (like
job postings) are recorded with 0 rather than being skipped.

### Generate an analytics report

```bash
python main.py --report --input data/quotes.csv
```

```
╭──────────────── data/quotes.csv Summary ────────────────╮
│ Total records: 50                                        │
│ Scrape runs: 1                                            │
│ Unique authors: 28                                         │
╰────────────────────────────────────────────────────────────╯
              Top Authors
┏━━━━━━━━━━━━━━━━━┳━━━━━━━━┓
┃ Author          ┃ Quotes ┃
┡━━━━━━━━━━━━━━━━━╇━━━━━━━━┩
│ Albert Einstein │ 5      │
│ J.K. Rowling     │ 3      │
└─────────────────┴────────┘
```

### Re-running a scrape

Running the same scrape command again is safe — new records are appended,
and any record that's already present (matched by a hash of its key
fields) is silently skipped, so the CSV never accumulates duplicates even
across many runs over time.

## CLI Flags

| Flag        | Required with | Description                                  |
|-------------|----------------|-----------------------------------------------|
| `--source`  | scraping        | `quotes` or `news`                            |
| `--pages`   | optional         | Number of pages to scrape (default: 1)        |
| `--output`  | `--source`        | Destination CSV path                          |
| `--report`  | (standalone)        | Generate an analytics report instead of scraping |
| `--input`   | `--report`           | CSV file to analyze                           |

`--source` requires `--output`, and `--report` requires `--input` — the
CLI validates this combination up front and exits with a clear usage
error if you forget one.

## Target Sites & Scraping Policy

This project scrapes two public, scraping-friendly sites:

- **[quotes.toscrape.com](https://quotes.toscrape.com)** — a sandbox site built
  specifically by Scrapy/Zyte for practicing web scraping. It has no
  `robots.txt` restrictions and exists for this exact purpose.
- **[news.ycombinator.com](https://news.ycombinator.com)** (Hacker News) — a
  public site with a simple, static HTML front page. This project only reads
  the publicly listed front-page headlines, sends a descriptive `User-Agent`,
  and applies a polite delay between requests; it does not log in, scrape
  comment threads, or hit any rate-limited/authenticated endpoints.

The scraper deliberately avoids JavaScript-rendered sites, login-gated
content, and any site whose `robots.txt` disallows automated access.

## Error Handling

- **Network failures** (timeouts, connection errors, HTTP error codes) are
  retried up to 3 times with exponential backoff (1s, 2s, 4s...) before
  raising a `FetchError`. A failed page is logged and skipped — it doesn't
  stop the rest of the scrape run.
- **Malformed HTML blocks** (e.g. a quote missing its author) are skipped
  individually and logged, rather than crashing the whole parse.
- **Empty pages** (e.g. requesting a page number beyond the last one) stop
  the scrape early with a warning instead of writing empty/garbage rows.
- All runtime errors are logged via Python's `logging` module rather than
  bare `print()` calls, so output can be redirected/filtered like a real
  service log.

## Running Tests

```bash
python -m unittest discover tests/
```

```
Ran 16 tests in 0.03s

OK
```

Tests run entirely offline using mock HTML fixtures and fixture CSVs — no
live network access is required. Coverage includes: correct field
extraction for both parsers, malformed/empty-page handling, report
generation (total counts, top authors, top tags, longest/shortest text,
per-run grouping), and the empty-file/missing-file edge cases for the
analytics module.

## GitHub Collaboration Workflow

This project was developed using a standard feature-branch + pull-request
workflow:

**Branch naming:** `<type>/<short-description>`
- `feature/fetcher-retry-backoff`
- `feature/quotes-parser`
- `feature/news-parser`
- `feature/csv-dedup-storage`
- `feature/pandas-analytics-report`
- `fix/empty-page-early-stop`
- `test/parser-fixtures`

**Commit convention** (Conventional Commits):
```
feat: add fetch_page with retry and exponential backoff
feat: implement QuotesParser and NewsParser
feat: add CSVStorage with hash-based deduplication
feat: implement pandas analytics report
fix: stop scrape early on empty page instead of writing blank rows
test: add mock HTML fixtures for both parsers
docs: add README usage examples and scraping policy notes
```

**Pull request / review process used during development:**
1. Each feature (fetcher, parser, storage, analytics, CLI) was built on its
   own branch and opened as a separate PR, kept small enough to review in
   one sitting.
2. PR descriptions included what changed, why, and how it was tested
   (which unit tests cover the change).
3. CI ran `python -m unittest discover tests/` on every PR before merge.
4. Squash-merged into `main` after review, keeping `main`'s history to one
   commit per completed feature.

## Out of Scope

This project intentionally does not include:

- JavaScript-rendered sites (no Selenium/Playwright)
- Database storage (CSV only)
- Scheduled/automated recurring scrapes
- Data visualization charts (text/table reports only)
- Scraping sites that require login or block bots

## License

MIT
