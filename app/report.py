"""
report.py – Generate a human-readable summary report from scraped data.
"""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

DEFAULT_REPORT_PATH = Path("data/summary_report.txt")

RATING_LABEL = {1: "One ★", 2: "Two ★★", 3: "Three ★★★", 4: "Four ★★★★", 5: "Five ★★★★★"}


def generate_report(
    books: list[dict],
    report_path: Path = DEFAULT_REPORT_PATH,
) -> str:
    """
    Analyse *books* and write a plain-text summary report.

    Returns the report as a string (also written to *report_path*).
    """
    if not books:
        msg = "No data available to generate a report."
        logger.warning(msg)
        return msg

    report_path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(books)

    # Ensure numeric types
    df["price"] = pd.to_numeric(df.get("price", 0), errors="coerce").fillna(0)
    df["rating"] = pd.to_numeric(df.get("rating", 0), errors="coerce").fillna(0).astype(int)

    lines: list[str] = []
    _header(lines)

    # ── Overview ────────────────────────────────────────────────────────────
    lines += [
        "═" * 60,
        "  OVERVIEW",
        "═" * 60,
        f"  Total books scraped      : {len(df):,}",
        f"  Unique categories        : {df['category'].nunique():,}",
        f"  Average price            : £{df['price'].mean():.2f}",
        f"  Min price                : £{df['price'].min():.2f}",
        f"  Max price                : £{df['price'].max():.2f}",
        "",
    ]

    # ── Books per category ───────────────────────────────────────────────
    lines += ["═" * 60, "  BOOKS COUNT BY CATEGORY", "═" * 60]
    cat_counts = (
        df.groupby("category")
        .size()
        .reset_index(name="count")
        .sort_values("count", ascending=False)
    )
    for _, row in cat_counts.iterrows():
        lines.append(f"  {row['category']:<35} {row['count']:>4}")
    lines.append("")

    # ── Average price by category ────────────────────────────────────────
    lines += ["═" * 60, "  AVERAGE PRICE BY CATEGORY (£)", "═" * 60]
    avg_price = (
        df.groupby("category")["price"]
        .mean()
        .reset_index()
        .rename(columns={"price": "avg_price"})
        .sort_values("avg_price", ascending=False)
    )
    for _, row in avg_price.iterrows():
        lines.append(f"  {row['category']:<35} £{row['avg_price']:>7.2f}")
    lines.append("")

    # ── Top 10 most expensive books ──────────────────────────────────────
    lines += ["═" * 60, "  TOP 10 MOST EXPENSIVE BOOKS", "═" * 60]
    top10 = df.nlargest(10, "price")[["title", "category", "price"]]
    for i, (_, row) in enumerate(top10.iterrows(), 1):
        title = row["title"][:40] + "…" if len(row["title"]) > 40 else row["title"]
        lines.append(f"  {i:>2}. {title:<42}  £{row['price']:.2f}  ({row['category']})")
    lines.append("")

    # ── Rating distribution ──────────────────────────────────────────────
    lines += ["═" * 60, "  RATING-WISE COUNT", "═" * 60]
    rating_counts = df["rating"].value_counts().sort_index(ascending=False)
    for star, count in rating_counts.items():
        label = RATING_LABEL.get(int(star), f"{star} stars")
        bar = "█" * min(count // 5, 40)
        lines.append(f"  {label:<14}  {count:>5}  {bar}")
    lines.append("")

    # ── Availability summary ─────────────────────────────────────────────
    lines += ["═" * 60, "  AVAILABILITY SUMMARY", "═" * 60]
    # Simplify availability text to In Stock / Out of Stock
    df["avail_simple"] = df["availability"].apply(
        lambda v: "In stock" if "In stock" in str(v) else "Out of stock"
    )
    for status, count in df["avail_simple"].value_counts().items():
        lines.append(f"  {status:<20} : {count:,}")
    lines.append("")

    _footer(lines)

    report_text = "\n".join(lines)
    report_path.write_text(report_text, encoding="utf-8")
    logger.info("Report written to %s", report_path)
    return report_text


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _header(lines: list[str]) -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines += [
        "",
        "╔" + "═" * 58 + "╗",
        "║" + "  BOOK SCRAPER – SUMMARY REPORT".center(58) + "║",
        "║" + f"  Generated: {now}".center(58) + "║",
        "╚" + "═" * 58 + "╝",
        "",
    ]


def _footer(lines: list[str]) -> None:
    lines += [
        "═" * 60,
        "  END OF REPORT",
        "═" * 60,
        "",
    ]
