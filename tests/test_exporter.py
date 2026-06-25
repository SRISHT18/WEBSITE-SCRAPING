"""
tests/test_exporter.py – Unit tests for app/exporter.py and app/database.py.
Uses temporary directories so no real data/ files are touched.
"""

import pytest
import pandas as pd
from pathlib import Path

from app.exporter import export_to_csv, load_from_csv
from app.database import save_books, load_books, init_db, count_books

# ---------------------------------------------------------------------------
# Sample data
# ---------------------------------------------------------------------------

SAMPLE_BOOKS = [
    {
        "upc": "abc123",
        "title": "A Great Book",
        "price": 12.99,
        "tax": 0.0,
        "availability": "In stock (5 available)",
        "rating": 4,
        "category": "Fiction",
        "description": "A wonderful story.",
        "product_url": "https://example.com/book/1",
        "image_url": "https://example.com/img/1.jpg",
        "num_reviews": 3,
    },
    {
        "upc": "def456",
        "title": "Another Book",
        "price": 7.50,
        "tax": 0.75,
        "availability": "Out of stock",
        "rating": 2,
        "category": "Mystery",
        "description": "A mysterious tale.",
        "product_url": "https://example.com/book/2",
        "image_url": "https://example.com/img/2.jpg",
        "num_reviews": 0,
    },
]


# ---------------------------------------------------------------------------
# CSV exporter tests
# ---------------------------------------------------------------------------

class TestExportToCsv:
    def test_creates_file(self, tmp_path):
        csv_path = tmp_path / "books.csv"
        export_to_csv(SAMPLE_BOOKS, csv_path=csv_path)
        assert csv_path.exists()

    def test_correct_row_count(self, tmp_path):
        csv_path = tmp_path / "books.csv"
        export_to_csv(SAMPLE_BOOKS, csv_path=csv_path)
        df = pd.read_csv(csv_path)
        assert len(df) == len(SAMPLE_BOOKS)

    def test_column_names_present(self, tmp_path):
        csv_path = tmp_path / "books.csv"
        export_to_csv(SAMPLE_BOOKS, csv_path=csv_path)
        df = pd.read_csv(csv_path)
        for col in ("title", "price", "category", "rating", "upc"):
            assert col in df.columns, f"Missing column: {col}"

    def test_price_values_correct(self, tmp_path):
        csv_path = tmp_path / "books.csv"
        export_to_csv(SAMPLE_BOOKS, csv_path=csv_path)
        df = pd.read_csv(csv_path)
        assert df["price"].tolist() == pytest.approx([12.99, 7.50])

    def test_empty_list_does_not_create_file(self, tmp_path):
        csv_path = tmp_path / "empty.csv"
        export_to_csv([], csv_path=csv_path)
        assert not csv_path.exists()

    def test_creates_parent_directory(self, tmp_path):
        csv_path = tmp_path / "nested" / "dir" / "books.csv"
        export_to_csv(SAMPLE_BOOKS, csv_path=csv_path)
        assert csv_path.exists()


class TestLoadFromCsv:
    def test_roundtrip(self, tmp_path):
        csv_path = tmp_path / "books.csv"
        export_to_csv(SAMPLE_BOOKS, csv_path=csv_path)
        loaded = load_from_csv(csv_path=csv_path)
        assert len(loaded) == len(SAMPLE_BOOKS)

    def test_missing_file_returns_empty_list(self, tmp_path):
        result = load_from_csv(csv_path=tmp_path / "nonexistent.csv")
        assert result == []

    def test_titles_preserved(self, tmp_path):
        csv_path = tmp_path / "books.csv"
        export_to_csv(SAMPLE_BOOKS, csv_path=csv_path)
        loaded = load_from_csv(csv_path=csv_path)
        titles = [b["title"] for b in loaded]
        assert "A Great Book" in titles
        assert "Another Book" in titles


# ---------------------------------------------------------------------------
# Database tests
# ---------------------------------------------------------------------------

class TestSaveAndLoadBooks:
    def test_save_returns_correct_count(self, tmp_path):
        db_path = tmp_path / "test.db"
        n = save_books(SAMPLE_BOOKS, db_path=db_path)
        assert n == len(SAMPLE_BOOKS)

    def test_books_persisted(self, tmp_path):
        db_path = tmp_path / "test.db"
        save_books(SAMPLE_BOOKS, db_path=db_path)
        loaded = load_books(db_path=db_path)
        assert len(loaded) == len(SAMPLE_BOOKS)

    def test_upsert_no_duplicates(self, tmp_path):
        db_path = tmp_path / "test.db"
        save_books(SAMPLE_BOOKS, db_path=db_path)
        save_books(SAMPLE_BOOKS, db_path=db_path)  # insert same data again
        loaded = load_books(db_path=db_path)
        assert len(loaded) == len(SAMPLE_BOOKS), "Duplicate rows found after upsert"

    def test_upsert_updates_existing_record(self, tmp_path):
        db_path = tmp_path / "test.db"
        save_books(SAMPLE_BOOKS, db_path=db_path)
        # Update price
        updated = [dict(SAMPLE_BOOKS[0], price=99.99), SAMPLE_BOOKS[1]]
        save_books(updated, db_path=db_path)
        loaded = load_books(db_path=db_path)
        prices = {b["upc"]: b["price"] for b in loaded}
        assert prices["abc123"] == pytest.approx(99.99)

    def test_filter_by_category(self, tmp_path):
        db_path = tmp_path / "test.db"
        save_books(SAMPLE_BOOKS, db_path=db_path)
        fiction = load_books(db_path=db_path, category="Fiction")
        assert len(fiction) == 1
        assert fiction[0]["title"] == "A Great Book"

    def test_filter_by_rating(self, tmp_path):
        db_path = tmp_path / "test.db"
        save_books(SAMPLE_BOOKS, db_path=db_path)
        two_star = load_books(db_path=db_path, rating=2)
        assert len(two_star) == 1
        assert two_star[0]["title"] == "Another Book"

    def test_filter_by_category_and_rating(self, tmp_path):
        db_path = tmp_path / "test.db"
        save_books(SAMPLE_BOOKS, db_path=db_path)
        result = load_books(db_path=db_path, category="Fiction", rating=4)
        assert len(result) == 1

    def test_filter_no_match(self, tmp_path):
        db_path = tmp_path / "test.db"
        save_books(SAMPLE_BOOKS, db_path=db_path)
        result = load_books(db_path=db_path, category="NonExistent")
        assert result == []

    def test_count_books(self, tmp_path):
        db_path = tmp_path / "test.db"
        save_books(SAMPLE_BOOKS, db_path=db_path)
        assert count_books(db_path=db_path) == len(SAMPLE_BOOKS)

    def test_count_empty_db(self, tmp_path):
        db_path = tmp_path / "missing.db"
        assert count_books(db_path=db_path) == 0

    def test_load_missing_db_returns_empty(self, tmp_path):
        result = load_books(db_path=tmp_path / "missing.db")
        assert result == []

    def test_all_fields_saved(self, tmp_path):
        db_path = tmp_path / "test.db"
        save_books([SAMPLE_BOOKS[0]], db_path=db_path)
        loaded = load_books(db_path=db_path)
        book = loaded[0]
        assert book["upc"] == "abc123"
        assert book["title"] == "A Great Book"
        assert book["category"] == "Fiction"
        assert book["num_reviews"] == 3
        assert book["image_url"] == "https://example.com/img/1.jpg"
