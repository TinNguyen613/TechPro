"""Breaks the shop or its data on purpose. Each check must notice, or it proves nothing."""

import pytest
from django.core.paginator import Paginator
from django.db import connection
from django.db.models import Q

from catalog import selectors, views
from catalog.models import Product, ProductVariant

from . import checks
from .compare import AppMismatch
from .integrity import audit_database

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.case(
        group="Tự kiểm tra bộ kiểm thử",
        title="Cài lỗi vào, phép kiểm tra phải phát hiện",
        advice="Phép kiểm tra tương ứng trong checks.py chưa đủ chặt.",
    ),
]


class LosesLastItem(Paginator):
    """Every page silently drops its last product."""

    def page(self, number):
        page = super().page(number)
        page.object_list = list(page.object_list)[:-1]
        return page


def _strict_minimum(original):
    def list_products(*, price_min=None, **filters):
        return original(price_min=None if price_min is None else price_min + 1, **filters)

    return list_products


def _accent_sensitive(products, query):
    return products.filter(name__icontains=query)


def _some_product_on_sale(reference):
    """The middle one: a check that only reads the start of the list would miss it."""
    cards = reference.cards()
    return cards[len(cards) // 2]


def _smallest_category(reference):
    """Few pages to open, yet at least one product to lose."""
    sizes = {c.slug: len(reference.cards(category=c.slug)) for c in reference.dataset.categories}
    return min((slug for slug, count in sizes.items() if count), key=sizes.get)


def _change_one_price(reference, monkeypatch):
    sku = _some_product_on_sale(reference).sku
    variant = ProductVariant.objects.get(sku=sku)
    ProductVariant.objects.filter(sku=sku).update(list_price=variant.list_price + 1_000)


def _hide_one_product(reference, monkeypatch):
    slug = _some_product_on_sale(reference).slug
    Product.objects.filter(slug=slug).update(is_active=False)


BREAKS = {
    "trang mất sản phẩm cuối": (
        lambda reference, mp: mp.setattr(views, "Paginator", LosesLastItem),
        lambda reference, shop: checks.check_pagination(
            reference, shop, category=_smallest_category(reference)
        ),
    ),
    "tìm kiếm phân biệt dấu": (
        lambda reference, mp: mp.setattr(selectors, "_search", _accent_sensitive),
        lambda reference, shop: checks.check_name_search(reference),
    ),
    "khoảng giá bỏ giá biên": (
        lambda reference, mp: mp.setattr(
            selectors, "list_products", _strict_minimum(selectors.list_products)
        ),
        lambda reference, shop: checks.check_price_ranges(reference),
    ),
    "danh mục cha bỏ sót con": (
        lambda reference, mp: mp.setattr(
            selectors, "_in_category", lambda category: Q(category=category)
        ),
        lambda reference, shop: checks.check_categories(reference),
    ),
    "sắp xếp giá ngược": (
        lambda reference, mp: mp.setitem(selectors.SORTS, "price_asc", ("", ["-sale_price"])),
        lambda reference, shop: checks.check_sort(reference, "price_asc"),
    ),
    "một giá bị đổi": (
        _change_one_price,
        lambda reference, shop: checks.check_sort(reference, "deal"),
    ),
    "một sản phẩm biến mất": (
        _hide_one_product,
        lambda reference, shop: checks.check_sort(reference, "deal"),
    ),
}


@pytest.mark.parametrize("name", BREAKS)
def test_checks_notice_a_broken_shop(name, reference, shop, monkeypatch, evidence):
    break_shop, check = BREAKS[name]
    check(reference, shop)  # healthy first, so the failure below comes from the break
    break_shop(reference, monkeypatch)
    try:
        check(reference, shop)
    except AppMismatch as error:
        evidence["đã phát hiện"] = str(error)[:200]
    else:
        pytest.fail(f"Không phát hiện được lỗi cài vào: {name}")


def test_audit_notices_corrupt_rows(evidence):
    """Remove the constraints inside this test's transaction, then damage one row of each kind."""
    with connection.cursor() as cursor:
        cursor.execute(
            """SELECT format('ALTER TABLE %s DROP CONSTRAINT %I CASCADE',
                             conrelid::regclass, conname)
               FROM pg_constraint
               WHERE conrelid::regclass::text IN
                     ('catalog_product', 'catalog_productvariant', 'catalog_category')
                 AND contype IN ('c', 'f', 'u')"""
        )
        for (statement,) in cursor.fetchall():
            cursor.execute(statement)
        damage = {
            "duplicate_sku": """UPDATE catalog_productvariant SET sku =
                (SELECT sku FROM catalog_productvariant WHERE id = 1) WHERE id = 5""",
            "missing_sku": "UPDATE catalog_productvariant SET sku = ' ' WHERE id = 2",
            "missing_name": "UPDATE catalog_product SET name = '' WHERE id = 1",
            "bad_price": "UPDATE catalog_productvariant SET sale_price = 0 WHERE id = 3",
            "bad_stock": "UPDATE catalog_productvariant SET on_hand = -1 WHERE id = 4",
            "product_without_category": """UPDATE catalog_product
                SET category_id = 999999 WHERE id = 2""",
            "product_without_brand": "UPDATE catalog_product SET brand_id = 999999 WHERE id = 3",
            "variant_without_product": """UPDATE catalog_productvariant
                SET product_id = 999999999 WHERE id = 1""",
            "category_without_parent": """UPDATE catalog_category
                SET parent_id = 999999 WHERE id = 5""",
        }
        for statement in damage.values():
            cursor.execute(statement)
        found = audit_database(cursor)
    if found.keys() != damage.keys() or any(len(ids) != 1 for ids in found.values()):
        pytest.fail(f"Mong đợi mỗi loại đúng 1 dòng, thực tế: {found}")
    evidence["loại lỗi cài vào"] = len(damage)
    evidence["loại lỗi tìm ra"] = len(found)
