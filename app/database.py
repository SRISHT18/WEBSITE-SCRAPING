"""
database.py – SQLite persistence layer.
Uses only the standard library (sqlite3) – no ORM required.
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Iterable

logger = logging.getLogger(__name__)

DEFAULT_DB_PATH = Path("data/books.db")

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS books (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    upc          TEXT    UNIQUE,
    title        TEXT    NOT NULL,
    price        REAL    DEFAULT 0.0,
    tax          REAL    DEFAULT 0.0,
    availability TEXT,
    rating       INTEGER DEFAULT 0,
    category     TEXT,
    description  TEXT,
    product_url  TEXT    UNIQUE,
    image_url    TEXT,
    num_reviews  INTEGER DEFAULT 0,
    scraped_at   DATETIME DEFAULT CURRENT_TIMESTAMP
);
"""

UPSERT_SQL = """
INSERT INTO books (
    upc, title, price, tax, availability, rating,
    category, description, product_url, image_url, num_reviews
)
VALUES (
    :upc, :title, :price, :tax, :availability, :rating,
    :category, :description, :product_url, :image_url, :num_reviews
)
ON CONFLICT(upc) DO UPDATE SET
    title        = excluded.title,
    price        = excluded.price,
    tax          = excluded.tax,
    availability = excluded.availability,
    rating       = excluded.rating,
    category     = excluded.category,
    description  = excluded.description,
    product_url  = excluded.product_url,
    image_url    = excluded.image_url,
    num_reviews  = excluded.num_reviews,
    scraped_at   = CURRENT_TIMESTAMP;
"""


def _connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


def init_db(db_path: Path = DEFAULT_DB_PATH) -> None:
    """Create the database and books table if they don't exist."""
    with _connect(db_path) as conn:
        conn.executescript(CREATE_TABLE_SQL)
    logger.info("Database initialised at %s", db_path)


def save_books(
    books: Iterable[dict],
    db_path: Path = DEFAULT_DB_PATH,
) -> int:
    """
    Upsert *books* into the database.
    Returns the number of rows inserted/updated.
    """
    init_db(db_path)
    rows = [_normalise(b) for b in books]
    if not rows:
        logger.warning("save_books called with empty list.")
        return 0

    with _connect(db_path) as conn:
        conn.executemany(UPSERT_SQL, rows)

    logger.info("Saved %d books to %s", len(rows), db_path)
    return len(rows)


def load_books(
    db_path: Path = DEFAULT_DB_PATH,
    category: str | None = None,
    rating: int | None = None,
) -> list[dict]:
    """
    Load books from the database, optionally filtered.

    Parameters
    ----------
    category : filter by category name (case-insensitive)
    rating   : filter by exact numeric rating (1-5)
    """
    if not db_path.exists():
        logger.warning("Database not found at %s", db_path)
        return []

    sql = "SELECT * FROM books WHERE 1=1"
    params: list = []

    if category:
        sql += " AND LOWER(category) = LOWER(?)"
        params.append(category)
    if rating is not None:
        sql += " AND rating = ?"
        params.append(rating)

    sql += " ORDER BY category, title"

    with _connect(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()

    return [dict(r) for r in rows]


def count_books(db_path: Path = DEFAULT_DB_PATH) -> int:
    if not db_path.exists():
        return 0
    with _connect(db_path) as conn:
        return conn.execute("SELECT COUNT(*) FROM books").fetchone()[0]


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _normalise(book: dict) -> dict:
    """Ensure all expected keys are present with sensible defaults."""
    return {
        "upc":          book.get("upc") or book.get("product_url", ""),
        "title":        book.get("title", ""),
        "price":        float(book.get("price", 0) or 0),
        "tax":          float(book.get("tax", 0) or 0),
        "availability": book.get("availability", ""),
        "rating":       int(book.get("rating", 0) or 0),
        "category":     book.get("category", ""),
        "description":  book.get("description", ""),
        "product_url":  book.get("product_url", ""),
        "image_url":    book.get("image_url", ""),
        "num_reviews":  int(book.get("num_reviews", 0) or 0),
    }
