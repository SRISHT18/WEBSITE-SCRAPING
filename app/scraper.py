"""
scraper.py – Network I/O and scraping orchestration.
All requests go through here; parser.py stays pure HTML logic.
"""

from __future__ import annotations

import logging
import time
from typing import Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from app.parser import (
    parse_categories,
    parse_book_list,
    parse_next_page_url,
    parse_book_detail,
)

logger = logging.getLogger(__name__)

BASE_URL = "https://books.toscrape.com/"
DEFAULT_DELAY = 0.5          # seconds between requests (be polite)
DEFAULT_TIMEOUT = 15         # seconds per request
MAX_RETRIES = 3


def _build_session() -> requests.Session:
    """Return a Session with automatic retry logic."""
    session = requests.Session()
    retry = Retry(
        total=MAX_RETRIES,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    session.headers.update(
        {
            "User-Agent": (
                "Mozilla/5.0 (compatible; BookScraper/1.0; "
                "+https://github.com/example/book-scraper)"
            )
        }
    )
    return session


def _get(session: requests.Session, url: str, delay: float = DEFAULT_DELAY) -> Optional[str]:
    """Fetch *url* and return raw HTML, or None on failure."""
    time.sleep(delay)
    try:
        resp = session.get(url, timeout=DEFAULT_TIMEOUT)
        resp.raise_for_status()
        logger.debug("GET %s [%d]", url, resp.status_code)
        return resp.text
    except requests.RequestException as exc:
        logger.error("Request failed for %s: %s", url, exc)
        return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def scrape_categories() -> list[dict]:
    """Fetch homepage and return all category {name, url} dicts."""
    session = _build_session()
    logger.info("Fetching homepage: %s", BASE_URL)
    html = _get(session, BASE_URL, delay=0)
    if not html:
        logger.error("Could not fetch homepage.")
        return []
    cats = parse_categories(html)
    logger.info("Found %d categories", len(cats))
    return cats


def scrape_category(
    category: dict,
    fetch_details: bool = True,
    delay: float = DEFAULT_DELAY,
) -> list[dict]:
    """
    Scrape all books in a single *category*, following pagination.

    Parameters
    ----------
    category      : dict with keys 'name' and 'url'
    fetch_details : if True, visit each book's detail page for full data
    delay         : seconds to wait between requests
    """
    session = _build_session()
    books: list[dict] = []
    url: Optional[str] = category["url"]
    page = 1

    while url:
        logger.info("  Scraping %s – page %d (%s)", category["name"], page, url)
        html = _get(session, url, delay=delay)
        if not html:
            logger.warning("  Skipping page %d for '%s' (failed request)", page, category["name"])
            break

        page_books = parse_book_list(html, category["name"], url)
        logger.debug("  Found %d books on page %d", len(page_books), page)

        if fetch_details:
            for book in page_books:
                detail_html = _get(session, book["product_url"], delay=delay)
                if detail_html:
                    parse_book_detail(detail_html, book)
                else:
                    logger.warning("  Could not fetch detail page: %s", book["product_url"])

        books.extend(page_books)
        url = parse_next_page_url(html, url)
        page += 1

    logger.info("  Total books scraped for '%s': %d", category["name"], len(books))
    return books


def scrape_all(
    fetch_details: bool = True,
    delay: float = DEFAULT_DELAY,
    category_filter: Optional[str] = None,
) -> list[dict]:
    """
    Scrape every category (or a specific one) and return a flat list of book dicts.

    Parameters
    ----------
    fetch_details    : visit detail pages (slower but more complete)
    delay            : politeness delay between requests
    category_filter  : if provided, only scrape this category name (case-insensitive)
    """
    categories = scrape_categories()
    if not categories:
        return []

    if category_filter:
        categories = [
            c for c in categories if c["name"].lower() == category_filter.lower()
        ]
        if not categories:
            logger.error("Category '%s' not found.", category_filter)
            return []

    all_books: list[dict] = []
    for idx, cat in enumerate(categories, 1):
        logger.info("[%d/%d] Scraping category: %s", idx, len(categories), cat["name"])
        books = scrape_category(cat, fetch_details=fetch_details, delay=delay)
        all_books.extend(books)

    logger.info("Scraping complete. Total books: %d", len(all_books))
    return all_books
