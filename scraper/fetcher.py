"""HTTP fetching logic with retries, exponential backoff, and polite delays."""

import time
import logging

import requests

logger = logging.getLogger(__name__)

USER_AGENT = (
    "Mozilla/5.0 (compatible; PortfolioScraperBot/1.0; "
    "+https://github.com/example/web-scraper-data-analyzer)"
)

DEFAULT_TIMEOUT = 10  # seconds
DEFAULT_DELAY = 1.0  # polite delay between requests, in seconds


class FetchError(Exception):
    """Raised when a page cannot be fetched after all retries are exhausted."""
    pass


def fetch_page(url: str, retries: int = 3, timeout: int = DEFAULT_TIMEOUT,
               delay: float = DEFAULT_DELAY) -> str:
    """Fetch a URL's HTML content with retry and exponential backoff.

    Args:
        url: the page URL to fetch
        retries: number of attempts before giving up
        timeout: per-request timeout in seconds
        delay: polite delay (seconds) to sleep before each request

    Returns:
        The page's HTML content as a string.

    Raises:
        FetchError: if all retries are exhausted without a successful response.
    """
    headers = {"User-Agent": USER_AGENT}
    last_exception = None

    for attempt in range(1, retries + 1):
        try:
            # Polite delay before every request, including the first.
            time.sleep(delay)

            response = requests.get(url, headers=headers, timeout=timeout)
            response.raise_for_status()
            logger.info("Fetched %s (status %s, attempt %d)", url, response.status_code, attempt)
            return response.text

        except requests.exceptions.RequestException as e:
            last_exception = e
            logger.warning("Attempt %d/%d failed for %s: %s", attempt, retries, url, e)
            if attempt < retries:
                backoff = 2 ** (attempt - 1)  # exponential backoff: 1s, 2s, 4s...
                time.sleep(backoff)

    raise FetchError(f"Failed to fetch {url} after {retries} attempts: {last_exception}")
