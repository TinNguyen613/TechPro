"""What simulated visitors open, and what each page must contain to count as correct."""

import random

from catalog.views import PAGE_SIZE
from testing.data_testing.shop import page_count
from testing.factories.product_factory import SERIES

VARIETY = 40


def _number(value):
    return f"{value:,}".replace(",", ".")


def _list_case(reference, params, page=1, **filters):
    """A list page together with the total and first product it has to show."""
    cards = reference.cards(**filters)
    expect = [f">{_number(len(cards))} sản phẩm</p>"]
    if cards:
        expect.append(f"?v={cards[(page - 1) * PAGE_SIZE].sku}")
    if page > 1:
        params = {**params, "page": page}
    return {"path": "/san-pham/", "params": params, "expect": expect}


def build_plan(reference):
    """Pages per function, spread over the whole dataset and repeatable from its seed."""
    rng = random.Random(reference.dataset.seed)
    everything = reference.cards()
    last = page_count(len(everything))
    leaves = [c.slug for c in reference.dataset.categories if c.parent]
    pages = sorted({1 + i * (last - 1) // (VARIETY - 1) for i in range(VARIETY)} - {1})
    chosen = rng.sample(everything, min(VARIETY, len(everything)))
    filters = []
    for slug in leaves:
        low = rng.randrange(1, 10) * 1_000_000
        values = {"category": slug, "price_min": low, "price_max": low * 4, "sort": "price_asc"}
        filters.append(_list_case(reference, values, **values))
    return [
        {
            "name": "Trang chủ",
            "weight": 2,
            "cases": [
                {"path": "/", "params": {}, "expect": [f"?v={c.sku}" for c in everything[:4]]}
            ],
        },
        {"name": "Danh sách sản phẩm", "weight": 3, "cases": [_list_case(reference, {})]},
        {
            "name": "Phân trang",
            "weight": 2,
            # A shop with a single page has nothing to page through.
            "cases": [_list_case(reference, {}, page=p) for p in pages]
            or [_list_case(reference, {})],
        },
        {
            "name": "Tìm kiếm",
            "weight": 3,
            "cases": [_list_case(reference, {"q": word}, query=word) for word in SERIES]
            + [_list_case(reference, {"q": c.sku}, query=c.sku) for c in chosen[:12]],
        },
        {"name": "Lọc sản phẩm", "weight": 2, "cases": filters},
        {
            "name": "Chi tiết sản phẩm",
            "weight": 4,
            "cases": [
                {"path": f"/san-pham/{c.slug}/", "params": {}, "expect": [c.sku]} for c in chosen
            ],
        },
    ]
