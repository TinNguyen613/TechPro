"""B. Search."""

import pytest

from . import checks
from .compare import AppMismatch

pytestmark = pytest.mark.django_db
ADVICE = "Xem _search trong catalog/selectors.py."


@pytest.mark.case(group="Tìm kiếm", title="Theo SKU, chia nhóm phủ mọi sản phẩm", advice=ADVICE)
def test_sku_groups(reference, evidence):
    evidence.update(checks.check_sku_search(reference))


@pytest.mark.case(group="Tìm kiếm", title="Theo SKU đầy đủ, trải đều bộ dữ liệu", advice=ADVICE)
def test_exact_sku(reference, evidence):
    evidence.update(checks.check_exact_sku(reference))


@pytest.mark.case(
    group="Tìm kiếm",
    title="Theo tên: có dấu, không dấu, chữ hoa, đảo từ, Unicode tách dấu",
    advice=ADVICE,
)
def test_names(reference, evidence):
    evidence.update(checks.check_name_search(reference))


@pytest.mark.case(
    group="Tìm kiếm",
    title="Từ khóa không tồn tại và ký tự đặc biệt",
    advice="Từ khóa phải được thoát ký tự trước khi vào biểu thức tìm kiếm.",
)
def test_absent_words(shop, reference, evidence):
    # Words of regular expressions, LIKE and SQL must be treated as plain text.
    words = ["khongtontai", "zzzz 999999", "%", "_", ".*", "'; --", "()[]", "***"]
    for word in words:
        expected = len(reference.cards(query=word))
        total, cards = shop.list_page(q=word)
        if (total, len(cards)) != (0, 0) or expected:
            raise AppMismatch(f"Tìm {word!r} ra {total} sản phẩm, mong đợi 0")
    evidence["kịch bản"] = len(words)
