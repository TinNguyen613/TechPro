"""Reads the shop like a visitor: requests a page and parses the HTML that comes back."""

import html
import math
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import unquote, urlencode

from django.core.handlers.wsgi import WSGIHandler
from django.db import connection
from django.test import RequestFactory

from catalog import selectors
from catalog.models import Brand, Category
from catalog.views import PAGE_SIZE

from .reference import Card

LIST_URL = "/san-pham/"
WORKERS = 4
CARD = re.compile(
    r'<a href="/san-pham/(?P<slug>[^/"]+)/\?v=(?P<sku>[^"]+)"(?P<body>.*?)</a>', re.DOTALL
)
TOTAL = re.compile(r">([\d.]+) sản phẩm</p>")


class Shop:
    def __init__(self):
        # Unlike django.test.Client this keeps no copy of every template context.
        self.handler = WSGIHandler()
        self.requests = RequestFactory(SERVER_NAME="localhost")

    def get(self, path, **params):
        response = self.handler.get_response(
            self.requests.get(f"{path}?{urlencode(params, doseq=True)}")
        )
        return response.status_code, response.content.decode()

    def list_page(self, **params):
        """(total shown, cards shown) of one list page."""
        status, text = self.get(LIST_URL, **params)
        assert status == 200, f"{LIST_URL} {params} trả về {status}"
        total = TOTAL.search(text)
        assert total, "Không thấy số lượng sản phẩm trên trang"
        return int(total[1].replace(".", "")), [_card(m) for m in CARD.finditer(text)]

    def list_pages(self, pages, **params):
        """Several pages at once, in the given order. Each thread has its own connection."""
        pages = list(pages)
        found = {}

        def visit(numbers):
            try:
                for number in numbers:
                    found[number] = self.list_page(page=number, **params)
            finally:
                connection.close()  # or the test database cannot be dropped afterwards

        with ThreadPoolExecutor(WORKERS) as pool:
            shares = [pages[i::WORKERS] for i in range(WORKERS)]
            for future in [pool.submit(visit, share) for share in shares]:
                future.result()
        return [found[number] for number in pages]


def _card(match):
    body = match["body"]
    price = re.search(r"text-red-600\">([\d.]+)đ<", body)[1]
    listed = re.search(r"<s [^>]*>([\d.]+)đ</s>", body)
    count = re.search(r"<span>(\d+) phiên bản</span>", body)
    number = lambda text: int(text.replace(".", ""))  # noqa: E731
    return Card(
        slug=match["slug"],
        sku=unquote(match["sku"]),
        name=html.unescape(re.search(r"<h3[^>]*>(.*?)</h3>", body, re.DOTALL)[1]),
        sale_price=number(price),
        list_price=number(listed[1]) if listed else number(price),
        in_stock="Còn hàng" in body,
        variant_count=int(count[1]) if count else 1,
    )


def page_count(total):
    return max(1, math.ceil(total / PAGE_SIZE))


def query_cards(*, category=None, brands=(), **filters):
    """The complete result of the shop's list query, without paging."""
    if category:
        category = Category.objects.get(slug=category)
    if brands:
        brands = list(Brand.objects.filter(slug__in=brands))
    products = selectors.list_products(category=category, brands=brands, **filters)
    return [
        Card(
            p.slug, p.sku, p.name, p.sale_price, p.list_price, p.stock > 0, p.variant_count
        )
        for p in products
    ]  # fmt: skip
