"""
exporter.py – Export book data to CSV (and optionally other formats).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

DEFAULT_CSV_PATH = Path("data/books.csv")

COLUMN_ORDER = [
    "upc",
    "title",
    "category",
    "price",
    "tax",
    "availability",
    "rating",
    "num_reviews",
    "description",
    "product_url",
    "image_url",
]


def export_to_csv(
    books: list[dict],
    csv_path: Path = DEFAULT_CSV_PATH,
) -> Path:
    """
    Write *books* to a CSV file.

    Existing file is overwritten. Columns are ordered by COLUMN_ORDER;
    any extra keys in the dicts are appended at the end.
    """
    if not books:
        logger.warning("export_to_csv called with empty list – nothing written.")
        return csv_path

    csv_path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(books)

    # Reorder columns: known columns first, unknown extras after
    known = [c for c in COLUMN_ORDER if c in df.columns]
    extras = [c for c in df.columns if c not in COLUMN_ORDER]
    df = df[known + extras]

    df.to_csv(csv_path, index=False, encoding="utf-8")
    logger.info("Exported %d books to %s", len(df), csv_path)
    return csv_path


def load_from_csv(csv_path: Path = DEFAULT_CSV_PATH) -> list[dict]:
    """Load books previously saved to CSV and return as list of dicts."""
    if not csv_path.exists():
        logger.warning("CSV not found at %s", csv_path)
        return []
    df = pd.read_csv(csv_path, encoding="utf-8")
    return df.to_dict(orient="records")
