"""Reusable checks. Each raises AppMismatch, or returns the numbers for the report.

They are separate from the tests so `test_self_check.py` can run the very same
code against a shop that has been broken on purpose.
"""

import random
import unicodedata

from catalog.views import PAGE_SIZE
from testing.factories.product_factory import NOUNS, SERIES

from .compare import AppMismatch, compare
from .reference import alphabet_key, fold
from .shop import page_count, query_cards


def _slug(card):
    return card.slug


def _run(reference, cases):
    """Compare the complete result of each filter combination with the reference."""
    compared, matched = 0, set()
    for filters in cases:
        expected = reference.cards(**filters)
        order = None
        if filters.get("sort") == "name":
            order = lambda card: alphabet_key(card.name)  # noqa: E731
        label = ", ".join(f"{k}={str(v)[:60]}" for k, v in filters.items()) or "không lọc"
        compared += compare(label, expected, query_cards(**filters), key=_slug, order=order)
        matched.update(card.slug for card in expected)
    return {"kịch bản": len(cases), "bản ghi đối chiếu": compared, "sản phẩm": len(matched)}


def check_sku_search(reference):
    """Split the SKU space into at most 100 prefixes, so every product is searched for."""
    size = reference.dataset.size
    digits = 7
    group = 1
    while size > 100 * 10**group:
        group += 1
    prefixes = {f"{n:0{digits}d}"[: digits - group] for n in range(0, size, 10**group)}
    result = _run(reference, [{"query": f"QA-{prefix}"} for prefix in sorted(prefixes)])
    _require_all(reference, result)
    return result


def check_exact_sku(reference, amount=40):
    """Full SKUs taken at even steps through the dataset, first and last included."""
    skus = [v.sku for p in reference.dataset.products for v in p.variants]
    step = max(1, (len(skus) - 1) // amount)
    chosen = {*skus[::step], skus[-1]}
    return _run(reference, [{"query": sku.lower()} for sku in sorted(chosen)])


def check_name_search(reference):
    """Every noun of the catalog, typed in different ways. Together they find everything."""
    cases = []
    for noun in sorted({noun for nouns in NOUNS.values() for noun in nouns}):
        cases += [{"query": noun}, {"query": fold(noun).upper()}]
    for series in SERIES:
        cases.append({"query": unicodedata.normalize("NFD", series)})
        cases.append({"query": " ".join(reversed(fold(series).split()))})
    result = _run(reference, cases)
    _require_all(reference, result)
    return result


def _require_all(reference, result):
    everything = len(reference.cards())
    if result["sản phẩm"] != everything:
        raise AppMismatch(f"Chỉ tìm ra {result['sản phẩm']}/{everything} sản phẩm đang bán")


def check_categories(reference):
    """Leaves together are the whole shop and never overlap; parents include children."""
    categories = reference.dataset.categories
    result = _run(reference, [{"category": c.slug} for c in categories])
    leaves = [reference.cards(category=c.slug) for c in categories if c.parent]
    if sum(map(len, leaves)) != len(reference.cards()):
        raise AppMismatch("Các danh mục con không ghép lại đúng bằng toàn bộ sản phẩm")
    return result


def check_brands(reference):
    cases = [{"brands": [b.slug]} for b in reference.dataset.brands]
    result = _run(reference, cases)
    _require_all(reference, result)
    return result


def check_price_ranges(reference):
    """Boundaries are real prices, where "less than" and "at most" give different results."""
    prices = sorted({
        v.sale_price for p in reference.dataset.products if p.is_active
        for v in p.variants if v.is_active
    })  # fmt: skip
    marks = sorted({prices[i * (len(prices) - 1) // 8] for i in range(9)})
    cases = [{"price_min": p, "price_max": p} for p in marks]
    cases += [{"price_min": low, "price_max": high} for low, high in zip(marks, marks[1:])]
    cases += [{"price_max": marks[0]}, {"price_min": marks[-1]}, {"price_min": marks[-1] + 1}]
    return _run(reference, cases)


def check_combined_filters(reference, amount=40):
    """Random combinations, repeatable because they come from the dataset's seed."""
    rng = random.Random(reference.dataset.seed)
    products = [p for p in reference.dataset.products if p.is_active]
    cases = []
    for _ in range(amount):
        # Built around an existing product so results are seldom empty.
        p = rng.choice(products)
        price = p.variants[0].sale_price
        others = rng.sample([b.slug for b in reference.dataset.brands], 3)
        options = {
            "category": rng.choice([p.category] + [
                c.slug for c in reference.dataset.categories
                if not c.parent and p.category in reference.children[c.slug]
            ]),
            "brands": [p.brand, *others],
            "price_min": price * rng.randrange(50, 101) // 100,
            "price_max": price * rng.randrange(100, 200) // 100,
            "query": fold(p.name).split()[0],
        }  # fmt: skip
        chosen = rng.sample(sorted(options), rng.randrange(2, len(options) + 1))
        case = {name: options[name] for name in chosen}
        cases.append({**case, "sort": rng.choice(["deal", "price_asc", "price_desc", "newest"])})
    return _run(reference, cases)


def check_sort(reference, sort):
    return _run(reference, [{"sort": sort}])


def check_pagination(reference, shop, **params):
    """Visit every page over HTTP and join them: nothing missing, repeated or reordered."""
    filters = {k: v for k, v in params.items() if k != "q"}
    if "q" in params:
        filters["query"] = params["q"]
    expected = reference.cards(**filters)
    pages = page_count(len(expected))
    results = shop.list_pages(range(1, pages + 1), **params)
    label = ", ".join(f"{k}={v}" for k, v in params.items()) or "toàn bộ sản phẩm"
    for number, (total, cards) in enumerate(results, 1):
        size = PAGE_SIZE if number < pages else len(expected) - PAGE_SIZE * (pages - 1)
        if total != len(expected):
            raise AppMismatch(f"{label}, trang {number}: ghi {total}, phải là {len(expected)}")
        if len(cards) != size:
            raise AppMismatch(f"{label}, trang {number}: có {len(cards)} thẻ, phải có {size}")
    actual = [card for _, cards in results for card in cards]
    compare(label, expected, actual, key=_slug)
    return {"trang đã mở": pages, "bản ghi đối chiếu": len(actual), "sản phẩm": len(actual)}
