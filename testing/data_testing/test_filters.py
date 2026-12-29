"""D. Filters and E. sorting."""

import pytest

from . import checks
from .compare import AppMismatch, compare

pytestmark = pytest.mark.django_db
ADVICE = "Xem list_products trong catalog/selectors.py."


@pytest.mark.case(group="Bộ lọc", title="Danh mục con và danh mục cha", advice=ADVICE)
def test_categories(reference, evidence):
    evidence.update(checks.check_categories(reference))


@pytest.mark.case(group="Bộ lọc", title="Từng hãng", advice=ADVICE)
def test_brands(reference, evidence):
    evidence.update(checks.check_brands(reference))


@pytest.mark.case(group="Bộ lọc", title="Khoảng giá, gồm đúng giá biên", advice=ADVICE)
def test_price_ranges(reference, evidence):
    evidence.update(checks.check_price_ranges(reference))


@pytest.mark.case(group="Bộ lọc", title="Kết hợp nhiều điều kiện", advice=ADVICE)
def test_combined(reference, evidence):
    evidence.update(checks.check_combined_filters(reference))


@pytest.mark.case(
    group="Bộ lọc",
    title="Trạng thái: hàng ngừng bán không hiện với khách, admin lọc đúng",
    advice="Trang khách phải lọc is_active của cả sản phẩm và phiên bản.",
)
def test_status(shop, reference, admin_client, evidence):
    products = reference.dataset.products
    on_sale = {card.slug for card in reference.cards()}
    hidden = [p for p in products if p.slug not in on_sale]
    for p in hidden:
        status, _ = shop.get(f"/san-pham/{p.slug}/")
        if status != 404:
            raise AppMismatch(f"Trang {p.slug} đã ngừng bán nhưng trả về {status}")
    for value in (True, False):
        expected = sorted(p.slug for p in products if p.is_active == value)
        response = admin_client.get("/admin/catalog/product/", {"is_active__exact": int(value)})
        actual = sorted(response.context["cl"].queryset.values_list("slug", flat=True))
        compare(f"Admin lọc đang bán={value}", expected, actual)
    evidence["bản ghi đối chiếu"] = len(products)
    evidence["trang ngừng bán đã mở"] = len(hidden)


@pytest.mark.parametrize("sort", ["price_asc", "price_desc", "newest", "name", "deal"])
@pytest.mark.case(group="Sắp xếp", title="Toàn bộ sản phẩm", advice="Xem SORTS trong catalog/selectors.py.")
def test_sorting(reference, sort, evidence):
    evidence.update(checks.check_sort(reference, sort))
