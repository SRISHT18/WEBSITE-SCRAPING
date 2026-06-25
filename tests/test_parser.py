"""
tests/test_parser.py – Unit tests for app/parser.py.
All tests use local HTML strings; no network calls are made.
"""

import pytest
from app.parser import (
    parse_categories,
    parse_book_list,
    parse_next_page_url,
    parse_book_detail,
    _clean_price,
    RATING_MAP,
)

# ---------------------------------------------------------------------------
# Fixtures – minimal HTML snippets
# ---------------------------------------------------------------------------

HOMEPAGE_HTML = """
<html><body>
  <ul class="nav-list">
    <li>
      <ul>
        <li><a href="catalogue/category/books/travel_2/index.html">Travel</a></li>
        <li><a href="catalogue/category/books/mystery_3/index.html">Mystery</a></li>
        <li><a href="catalogue/category/books/science_22/index.html">Science</a></li>
      </ul>
    </li>
  </ul>
</body></html>
"""

LISTING_PAGE_HTML = """
<html><body>
  <ol class="row">
    <article class="product_pod">
      <div class="image_container">
        <a href="../../mystery/a-light-in-the-attic_1000/index.html">
          <img class="thumbnail" src="../../media/cache/a.jpg" alt="A Light in the Attic">
        </a>
      </div>
      <p class="star-rating Three"></p>
      <h3><a href="../../mystery/a-light-in-the-attic_1000/index.html"
             title="A Light in the Attic">A Light in the Attic</a></h3>
      <div class="product_price">
        <p class="price_color">£51.77</p>
        <p class="availability">In stock</p>
      </div>
    </article>
    <article class="product_pod">
      <div class="image_container">
        <a href="../../mystery/tipping-the-velvet_999/index.html">
          <img class="thumbnail" src="../../media/cache/b.jpg" alt="Tipping the Velvet">
        </a>
      </div>
      <p class="star-rating One"></p>
      <h3><a href="../../mystery/tipping-the-velvet_999/index.html"
             title="Tipping the Velvet">Tipping the Velvet</a></h3>
      <div class="product_price">
        <p class="price_color">£53.74</p>
        <p class="availability">Out of stock</p>
      </div>
    </article>
  </ol>
  <ul class="pager">
    <li class="next"><a href="page-2.html">next</a></li>
  </ul>
</body></html>
"""

LISTING_LAST_PAGE_HTML = """
<html><body>
  <ol class="row">
    <article class="product_pod">
      <p class="star-rating Five"></p>
      <h3><a href="../../mystery/last-book_1/index.html" title="Last Book">Last Book</a></h3>
      <div class="product_price">
        <p class="price_color">£10.00</p>
        <p class="availability">In stock</p>
      </div>
    </article>
  </ol>
</body></html>
"""

DETAIL_PAGE_HTML = """
<html><body>
  <article class="product_page">
    <div class="item active">
      <img src="../../media/cache/detail.jpg" alt="Cover">
    </div>
    <p>A fascinating book about mystery and intrigue.</p>
    <table class="table table-striped">
      <tr><th>UPC</th><td>a897fe39b1053632</td></tr>
      <tr><th>Price (excl. tax)</th><td>£51.77</td></tr>
      <tr><th>Price (incl. tax)</th><td>£51.77</td></tr>
      <tr><th>Tax</th><td>£0.00</td></tr>
      <tr><th>Availability</th><td>In stock (22 available)</td></tr>
      <tr><th>Number of reviews</th><td>0</td></tr>
    </table>
  </article>
</body></html>
"""


# ---------------------------------------------------------------------------
# Tests – parse_categories
# ---------------------------------------------------------------------------

class TestParseCategories:
    def test_returns_correct_count(self):
        cats = parse_categories(HOMEPAGE_HTML)
        assert len(cats) == 3

    def test_category_names(self):
        cats = parse_categories(HOMEPAGE_HTML)
        names = [c["name"] for c in cats]
        assert "Travel" in names
        assert "Mystery" in names
        assert "Science" in names

    def test_category_urls_are_absolute(self):
        cats = parse_categories(HOMEPAGE_HTML)
        for cat in cats:
            assert cat["url"].startswith("http"), f"Expected absolute URL, got: {cat['url']}"

    def test_empty_html_returns_empty_list(self):
        assert parse_categories("<html></html>") == []


# ---------------------------------------------------------------------------
# Tests – parse_book_list
# ---------------------------------------------------------------------------

class TestParseBookList:
    PAGE_URL = "https://books.toscrape.com/catalogue/category/books/mystery_3/index.html"

    def test_correct_book_count(self):
        books = parse_book_list(LISTING_PAGE_HTML, "Mystery", self.PAGE_URL)
        assert len(books) == 2

    def test_title_extracted(self):
        books = parse_book_list(LISTING_PAGE_HTML, "Mystery", self.PAGE_URL)
        assert books[0]["title"] == "A Light in the Attic"

    def test_price_is_float(self):
        books = parse_book_list(LISTING_PAGE_HTML, "Mystery", self.PAGE_URL)
        assert isinstance(books[0]["price"], float)
        assert books[0]["price"] == pytest.approx(51.77)

    def test_rating_is_int(self):
        books = parse_book_list(LISTING_PAGE_HTML, "Mystery", self.PAGE_URL)
        assert books[0]["rating"] == 3   # "Three"
        assert books[1]["rating"] == 1   # "One"

    def test_category_set_correctly(self):
        books = parse_book_list(LISTING_PAGE_HTML, "Mystery", self.PAGE_URL)
        assert all(b["category"] == "Mystery" for b in books)

    def test_product_url_is_absolute(self):
        books = parse_book_list(LISTING_PAGE_HTML, "Mystery", self.PAGE_URL)
        for b in books:
            assert b["product_url"].startswith("http"), f"Expected absolute URL: {b['product_url']}"

    def test_image_url_present(self):
        books = parse_book_list(LISTING_PAGE_HTML, "Mystery", self.PAGE_URL)
        assert books[0]["image_url"].startswith("http")

    def test_availability_captured(self):
        books = parse_book_list(LISTING_PAGE_HTML, "Mystery", self.PAGE_URL)
        assert "stock" in books[0]["availability"].lower()


# ---------------------------------------------------------------------------
# Tests – parse_next_page_url
# ---------------------------------------------------------------------------

class TestParseNextPageUrl:
    BASE = "https://books.toscrape.com/catalogue/category/books/mystery_3/index.html"

    def test_returns_next_url_when_present(self):
        url = parse_next_page_url(LISTING_PAGE_HTML, self.BASE)
        assert url is not None
        assert "page-2.html" in url

    def test_returns_none_on_last_page(self):
        url = parse_next_page_url(LISTING_LAST_PAGE_HTML, self.BASE)
        assert url is None

    def test_next_url_is_absolute(self):
        url = parse_next_page_url(LISTING_PAGE_HTML, self.BASE)
        assert url.startswith("http")


# ---------------------------------------------------------------------------
# Tests – parse_book_detail
# ---------------------------------------------------------------------------

class TestParseBookDetail:
    def _base_book(self):
        return {
            "title": "A Light in the Attic",
            "price": 51.77,
            "availability": "In stock",
            "rating": 3,
            "category": "Mystery",
            "product_url": "https://books.toscrape.com/catalogue/a-light_1000/index.html",
            "image_url": "",
        }

    def test_upc_extracted(self):
        book = parse_book_detail(DETAIL_PAGE_HTML, self._base_book())
        assert book["upc"] == "a897fe39b1053632"

    def test_description_extracted(self):
        book = parse_book_detail(DETAIL_PAGE_HTML, self._base_book())
        assert len(book["description"]) > 5

    def test_tax_is_float(self):
        book = parse_book_detail(DETAIL_PAGE_HTML, self._base_book())
        assert isinstance(book["tax"], float)
        assert book["tax"] == pytest.approx(0.0)

    def test_num_reviews_is_int(self):
        book = parse_book_detail(DETAIL_PAGE_HTML, self._base_book())
        assert isinstance(book["num_reviews"], int)
        assert book["num_reviews"] == 0

    def test_availability_updated_from_table(self):
        book = parse_book_detail(DETAIL_PAGE_HTML, self._base_book())
        assert "22 available" in book["availability"]

    def test_image_url_updated(self):
        book = parse_book_detail(DETAIL_PAGE_HTML, self._base_book())
        assert book["image_url"].startswith("http")


# ---------------------------------------------------------------------------
# Tests – _clean_price helper
# ---------------------------------------------------------------------------

class TestCleanPrice:
    @pytest.mark.parametrize("raw,expected", [
        ("£51.77", 51.77),
        ("$12.99", 12.99),
        ("Â£0.00", 0.0),
        ("53.74", 53.74),
        ("", 0.0),
        ("N/A", 0.0),
    ])
    def test_various_formats(self, raw, expected):
        assert _clean_price(raw) == pytest.approx(expected)


# ---------------------------------------------------------------------------
# Tests – RATING_MAP
# ---------------------------------------------------------------------------

class TestRatingMap:
    def test_all_five_ratings_present(self):
        for word in ("One", "Two", "Three", "Four", "Five"):
            assert word in RATING_MAP

    def test_values_are_1_to_5(self):
        assert sorted(RATING_MAP.values()) == [1, 2, 3, 4, 5]
