"""
cli.py – Command-line interface for the Book Scraper tool.

Usage examples
--------------
python main.py scrape
python main.py scrape --category Travel --no-details
python main.py export
python main.py report
python main.py search --category Mystery
python main.py search --rating 5
python main.py search --category "Science Fiction" --rating 4
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

# Deferred imports keep startup fast when only --help is needed.
DB_PATH = Path("data/books.db")
CSV_PATH = Path("data/books.csv")
REPORT_PATH = Path("data/summary_report.txt")

RATING_NAME_TO_INT = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "1": 1, "2": 2, "3": 3, "4": 4, "5": 5,
}


# ---------------------------------------------------------------------------
# Sub-command handlers
# ---------------------------------------------------------------------------

def cmd_scrape(args: argparse.Namespace) -> None:
    from app.scraper import scrape_all
    from app.database import save_books
    from app.exporter import export_to_csv

    logger.info("Starting scrape (category=%s, details=%s)", args.category, not args.no_details)
    books = scrape_all(
        fetch_details=not args.no_details,
        category_filter=args.category,
        delay=args.delay,
    )

    if not books:
        print("No books scraped. Check the logs for errors.")
        sys.exit(1)

    save_books(books, db_path=DB_PATH)
    export_to_csv(books, csv_path=CSV_PATH)
    print(f"\n✔  Scraped {len(books):,} books.")
    print(f"   SQLite  → {DB_PATH}")
    print(f"   CSV     → {CSV_PATH}")


def cmd_export(args: argparse.Namespace) -> None:
    from app.database import load_books
    from app.exporter import export_to_csv

    books = load_books(db_path=DB_PATH)
    if not books:
        print("No books found in the database. Run `scrape` first.")
        sys.exit(1)

    path = export_to_csv(books, csv_path=CSV_PATH)
    print(f"✔  Exported {len(books):,} books to {path}")


def cmd_report(args: argparse.Namespace) -> None:
    from app.database import load_books
    from app.report import generate_report

    books = load_books(db_path=DB_PATH)
    if not books:
        print("No books found in the database. Run `scrape` first.")
        sys.exit(1)

    report_text = generate_report(books, report_path=REPORT_PATH)
    print(report_text)
    print(f"\n✔  Report saved to {REPORT_PATH}")


def cmd_search(args: argparse.Namespace) -> None:
    from app.database import load_books

    rating_int: int | None = None
    if args.rating:
        rating_int = RATING_NAME_TO_INT.get(args.rating.lower())
        if rating_int is None:
            print(f"Invalid rating '{args.rating}'. Use One/Two/Three/Four/Five or 1-5.")
            sys.exit(1)

    books = load_books(db_path=DB_PATH, category=args.category, rating=rating_int)

    if not books:
        print("No matching books found.")
        return

    # Print results as a simple table
    _print_table(books)
    print(f"\n✔  {len(books):,} book(s) found.")


# ---------------------------------------------------------------------------
# Table formatter
# ---------------------------------------------------------------------------

def _print_table(books: list[dict], max_rows: int = 50) -> None:
    subset = books[:max_rows]
    if len(books) > max_rows:
        print(f"(Showing first {max_rows} of {len(books)} results)\n")

    w_title = min(max(len(b.get("title", "")) for b in subset), 45)
    w_cat   = min(max(len(b.get("category", "")) for b in subset), 25)

    header = (
        f"{'#':<4}  {'Title':<{w_title}}  {'Category':<{w_cat}}  "
        f"{'Price':>7}  {'Rating':>6}  {'Avail.'}"
    )
    print(header)
    print("─" * len(header))

    for i, b in enumerate(subset, 1):
        title = (b.get("title", "")[:w_title-1] + "…") if len(b.get("title", "")) > w_title else b.get("title", "")
        cat   = (b.get("category", "")[:w_cat-1] + "…") if len(b.get("category", "")) > w_cat else b.get("category", "")
        price = f"£{b.get('price', 0):.2f}"
        rating = "★" * int(b.get("rating", 0))
        avail = "In stock" if "In stock" in str(b.get("availability", "")) else "Out"
        print(f"{i:<4}  {title:<{w_title}}  {cat:<{w_cat}}  {price:>7}  {rating:<6}  {avail}")


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="main.py",
        description="📚 Book Scraper & Data Analyser – books.toscrape.com",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py scrape                          # Scrape everything
  python main.py scrape --category Travel        # Single category
  python main.py scrape --no-details             # Faster (listing pages only)
  python main.py export                          # Re-export DB → CSV
  python main.py report                          # Print + save summary report
  python main.py search --category Mystery       # Books by category
  python main.py search --rating Five            # Books by rating
  python main.py search --category Travel --rating 4
        """,
    )

    sub = parser.add_subparsers(dest="command", required=True)

    # ── scrape ────────────────────────────────────────────────────────────
    p_scrape = sub.add_parser("scrape", help="Scrape books from the website")
    p_scrape.add_argument(
        "--category", metavar="NAME",
        help="Scrape only this category (case-insensitive)"
    )
    p_scrape.add_argument(
        "--no-details", action="store_true",
        help="Skip detail pages (faster but less data)"
    )
    p_scrape.add_argument(
        "--delay", type=float, default=0.3, metavar="SECS",
        help="Delay between requests in seconds (default: 0.3)"
    )

    # ── export ────────────────────────────────────────────────────────────
    sub.add_parser("export", help="Export database to CSV")

    # ── report ────────────────────────────────────────────────────────────
    sub.add_parser("report", help="Generate and print summary report")

    # ── search ────────────────────────────────────────────────────────────
    p_search = sub.add_parser("search", help="Search books in the database")
    p_search.add_argument("--category", metavar="NAME", help="Filter by category name")
    p_search.add_argument(
        "--rating", metavar="STARS",
        help="Filter by rating: One/Two/Three/Four/Five or 1-5"
    )

    return parser


def run() -> None:
    parser = build_parser()
    args = parser.parse_args()

    dispatch = {
        "scrape": cmd_scrape,
        "export": cmd_export,
        "report": cmd_report,
        "search": cmd_search,
    }
    dispatch[args.command](args)
