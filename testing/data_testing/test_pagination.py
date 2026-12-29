"""C. Paging, over HTTP."""

import re

import pytest

from catalog.views import PAGE_SIZE

from . import checks
from .compare import AppMismatch, compare
from .shop import page_count

pytestmark = pytest.mark.django_db
ADVICE = "Thứ tự phải duy nhất (kết thúc bằng pk) và trang phải cắt đúng PAGE_SIZE."


@pytest.mark.case(
    group="Phân trang", title="Mở mọi trang, ghép lại đúng toàn bộ sản phẩm", advice=ADVICE
)
def test_every_page(shop, reference, evidence):
    evidence.update(checks.check_pagination(reference, shop))


@pytest.mark.case(
    group="Phân trang", title="Mở mọi trang khi đang lọc, tìm và sắp xếp", advice=ADVICE
)
def test_every_page_while_filtering(shop, reference, evidence):
    pages = records = 0
    for params in [{"category": "ssd", "sort": "newest"}, {"q": "chuot", "sort": "price_asc"}]:
        result = checks.check_pagination(reference, shop, **params)
        pages += result["trang đã mở"]
        records += result["bản ghi đối chiếu"]
    evidence.update({"trang đã mở": pages, "bản ghi đối chiếu": records})


@pytest.mark.case(
    group="Phân trang",
    title="Trang cuối và số trang không tồn tại",
    advice="Trang không hợp lệ phải đưa về trang đầu hoặc trang cuối, không báo lỗi.",
)
def test_edge_pages(shop, reference, evidence):
    expected = reference.cards()
    last = page_count(len(expected))
    first_cards = expected[:PAGE_SIZE]
    last_cards = expected[(last - 1) * PAGE_SIZE :]
    cases = {
        "": first_cards, "abc": first_cards, "1.5": first_cards,
        last: last_cards, last + 1: last_cards, 10**9: last_cards,
        0: last_cards, -1: last_cards,
    }  # fmt: skip
    for number, wanted in cases.items():
        total, cards = shop.list_page(page=number)
        if total != len(expected):
            raise AppMismatch(f"page={number}: ghi {total} sản phẩm, phải là {len(expected)}")
        compare(f"page={number}", wanted, cards, key=lambda card: card.slug)
    evidence["kịch bản"] = len(cases)


@pytest.mark.case(
    group="Phân trang",
    title="Thanh phân trang luôn có trang đầu, trang cuối, trang kề và không dài theo dữ liệu",
    advice="Xem page_numbers trong catalog/views.py.",
)
def test_page_links(shop, reference, evidence):
    last = page_count(len(reference.cards()))
    positions = sorted({1, 2, last // 2, last - 1, last} & set(range(1, last + 1)))
    for number in positions:
        _, text = shop.get("/san-pham/", page=number)
        nav = text.partition('aria-label="Phân trang"')[2].partition("</nav>")[0]
        links = [int(n) for n in re.findall(r"\?page=(\d+)", nav)]
        near = {n for n in (1, number - 1, number, number + 1, last) if 1 <= n <= last}
        wanted = near if last > 1 else set()
        if not wanted <= set(links) or len(links) != len(set(links)) or len(links) > 12:
            raise AppMismatch(f"Trang {number}/{last}: thanh phân trang có {links[:15]}")
    evidence["trang đã mở"] = len(positions)
