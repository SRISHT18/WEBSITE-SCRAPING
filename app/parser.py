"""
parser.py – HTML parsing utilities for Books to Scrape.
Separates all BeautifulSoup logic from network I/O.
"""

from __future__ import annotations

import logging
import re
from typing import Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

BASE_URL = "https://books.toscrape.com/"

RATING_MAP = {
    "One": 1,
    "Two": 2,
    "Three": 3,
    "Four": 4,
    "Five": 5,
}


# ---------------------------------------------------------------------------
# Category helpers
# ---------------------------------------------------------------------------

def parse_categories(html: str) -> list[dict]:
    """Return a list of {name, url} dicts from the homepage sidebar."""
    soup = BeautifulSoup(html, "lxml")
    nav = soup.select("ul.nav-list > li > ul > li > a")
    categories = []
    for tag in nav:
        name = tag.get_text(strip=True)
        url = urljoin(BASE_URL, tag["href"])
        categories.append({"name": name, "url": url})
    logger.debug("Parsed %d categories", len(categories))
    return categories


# ---------------------------------------------------------------------------
# Book listing helpers (catalogue pages)
# ---------------------------------------------------------------------------

def parse_book_list(html: str, category: str, page_url: str) -> list[dict]:
    """
    Parse a catalogue / listing page and return a list of partial book dicts.
    Each dict contains enough info to (a) display a summary and (b) fetch the
    detail page.
    """
    soup = BeautifulSoup(html, "lxml")
    books = []
    for article in soup.select("article.product_pod"):
        try:
            # Title
            h3 = article.select_one("h3 > a")
            title = h3["title"] if h3 else "Unknown"

            # Detail-page URL  (relative to the listing page)
            detail_href = h3["href"] if h3 else ""
            detail_url = _resolve_detail_url(detail_href, page_url)

            # Price
            price_tag = article.select_one("p.price_color")
            price = _clean_price(price_tag.get_text(strip=True) if price_tag else "0")

            # Availability
            avail_tag = article.select_one("p.availability")
            availability = avail_tag.get_text(strip=True) if avail_tag else "Unknown"

            # Rating (word on the <p> class, e.g. "Three")
            rating_tag = article.select_one("p.star-rating")
            rating_word = rating_tag["class"][1] if rating_tag else "Zero"
            rating = RATING_MAP.get(rating_word, 0)

            # Thumbnail image URL
            img_tag = article.select_one("img.thumbnail")
            image_url = ""
            if img_tag:
                src = img_tag.get("src", "")
                image_url = urljoin(page_url, src)

            books.append(
                {
                    "title": title,
                    "price": price,
                    "availability": availability,
                    "rating": rating,
                    "category": category,
                    "product_url": detail_url,
                    "image_url": image_url,
                }
            )
        except Exception as exc:
            logger.warning("Failed to parse a book card: %s", exc)
    return books


def parse_next_page_url(html: str, current_url: str) -> Optional[str]:
    """Return the absolute URL of the next page, or None if there isn't one."""
    soup = BeautifulSoup(html, "lxml")
    next_btn = soup.select_one("li.next > a")
    if not next_btn:
        return None
    href = next_btn["href"]
    return urljoin(current_url, href)


# ---------------------------------------------------------------------------
# Book detail page helpers
# ---------------------------------------------------------------------------

def parse_book_detail(html: str, book: dict) -> dict:
    """
    Enrich *book* with fields from its product detail page.
    Returns the updated dict.
    """
    soup = BeautifulSoup(html, "lxml")

    # Full-resolution image
    img = soup.select_one("div.item.active > img")
    if img:
        book["image_url"] = urljoin(BASE_URL, img["src"].lstrip("../"))

    # Description
    desc_tag = soup.select_one("article.product_page > p")
    book["description"] = desc_tag.get_text(strip=True) if desc_tag else ""

    # Product information table
    table = {}
    for row in soup.select("table.table-striped tr"):
        th = row.select_one("th")
        td = row.select_one("td")
        if th and td:
            table[th.get_text(strip=True)] = td.get_text(strip=True)

    book["upc"] = table.get("UPC", "")
    book["num_reviews"] = _safe_int(table.get("Number of reviews", "0"))
    book["tax"] = _clean_price(table.get("Tax", "0"))

    # Availability – use the detailed text from the table if available
    avail_text = table.get("Availability", book.get("availability", ""))
    book["availability"] = avail_text

    return book


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _clean_price(raw: str) -> float:
    """Strip currency symbols and convert to float."""
    cleaned = re.sub(r"[^\d.]", "", raw)
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def _safe_int(raw: str) -> int:
    try:
        return int(raw.strip())
    except (ValueError, AttributeError):
        return 0


def _resolve_detail_url(href: str, page_url: str) -> str:
    """
    The detail href on catalogue pages looks like
    '../../mystery/a-light-in-the-attic_1000/index.html'.
    We resolve it relative to the current listing URL.
    """
    if not href:
        return ""
    return urljoin(page_url, href)
