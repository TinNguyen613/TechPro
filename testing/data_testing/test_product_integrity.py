"""A. Integrity: the generated data, the rules of the application, the stored rows."""

from collections import Counter

import pytest
from django.core.exceptions import ValidationError
from django.db import DatabaseError, connection, transaction

from testing.factories.dataset import build_dataset
from testing.factories.product_factory import DEFECTS

from .compare import AppMismatch, DatasetError, compare
from .integrity import AUDITS, audit_database, find_defects

INTEGRITY = "Toàn vẹn dữ liệu"

# Defects the database itself lets through; only the form checks them.
FORM_ONLY = {"missing_name", "missing_sku"}


@pytest.mark.case(
    group="Dữ liệu kiểm thử",
    title="Cùng seed cho cùng dữ liệu, khác seed cho dữ liệu khác",
    advice="Tìm chỗ sinh dữ liệu dùng đồng hồ hoặc random không theo seed.",
)
def test_dataset_is_reproducible(dataset, evidence):
    again = build_dataset(dataset.size, dataset.seed)
    if again.fingerprint() != dataset.fingerprint():
        raise DatasetError("Sinh lại với cùng seed ra dữ liệu khác")
    if build_dataset(dataset.size, dataset.seed + 1).fingerprint() == dataset.fingerprint():
        raise DatasetError("Đổi seed nhưng dữ liệu không đổi")
    evidence["bản ghi đối chiếu"] = len(dataset.raw)


@pytest.mark.case(
    group="Dữ liệu kiểm thử",
    title="CSDL kiểm thử chứa đúng từng bản ghi đã sinh",
    advice="Xem testing/factories/loader.py. Chưa được kết luận gì về web khi mục này lỗi.",
)
def test_stored_rows_match_the_dataset(db, dataset, evidence):
    from testing.factories.loader import expected_rows, stored_rows

    try:
        evidence["bản ghi đối chiếu"] = compare(
            "CSDL kiểm thử", expected_rows(dataset), list(stored_rows()), key=lambda r: r[7]
        )
    except AppMismatch as error:
        raise DatasetError(str(error)) from error


@pytest.mark.case(
    group=INTEGRITY,
    title="Dò lỗi trong lô thô: đúng bản ghi, đúng loại lỗi, không báo nhầm",
    advice="Xem testing/data_testing/integrity.py.",
)
def test_every_injected_defect_is_found(dataset, evidence):
    found = find_defects(
        dataset.raw, {c.slug for c in dataset.categories}, {b.slug for b in dataset.brands}
    )
    injected = {number: {kind} for number, kind in dataset.injected.items()}
    if found != injected:
        missed = [n for n in injected if injected[n] != found.get(n)]
        wrong = [n for n in found if n not in injected]
        raise DatasetError(f"Bỏ sót hoặc sai loại: {missed[:5]}; báo nhầm: {wrong[:5]}")
    evidence["bản ghi đối chiếu"] = len(dataset.raw)
    evidence["lỗi cài vào"] = len(injected)
    evidence["lỗi tìm ra"] = len(found)


def _objects(record):
    """Unsaved model objects of a defective record."""
    from catalog.models import Brand, Category, Product, ProductVariant

    category = Category.objects.filter(slug=record.category).first()
    unknown = 10**9 if record.category and not category else None
    product = Product(
        slug=record.slug,
        name=record.name,
        category_id=category.pk if category else unknown,
        brand=Brand.objects.get(slug=record.brand),
        is_active=record.is_active,
    )
    v = record.variants[0]
    variant = ProductVariant(
        sku=v.sku, name=v.name, list_price=v.list_price, sale_price=v.sale_price,
        on_hand=v.on_hand, reserved=v.reserved, is_active=v.is_active,
    )  # fmt: skip
    return product, variant


@pytest.mark.case(
    group=INTEGRITY,
    title="Ứng dụng từ chối mọi loại dữ liệu sai",
    advice="Thêm ràng buộc trong Meta.constraints hoặc validator cho trường bị lọt.",
)
def test_application_rejects_every_defect(db, dataset, evidence):
    by_form, by_database = Counter(), Counter()
    records = {r.number: r for r in dataset.raw}
    for number, kind in dataset.injected.items():
        product, variant = _objects(records[number])
        # The admin form's checks.
        try:
            product.full_clean()
            variant.product_id = 1
            variant.full_clean()
        except ValidationError:
            by_form[kind] += 1
        # The database's own checks, as if some code skipped the form.
        try:
            with transaction.atomic():
                product.save()
                variant.product = product
                variant.save()
                connection.check_constraints()
                transaction.set_rollback(True)
        except DatabaseError:
            by_database[kind] += 1
    total = Counter(dataset.injected.values())
    if by_form != total:
        raise AppMismatch(f"Form để lọt: {dict(total - by_form)}")
    expected = Counter({k: n for k, n in total.items() if k not in FORM_ONLY})
    if by_database != expected:
        raise AppMismatch(f"CSDL chặn {dict(by_database)}, mong đợi {dict(expected)}")
    evidence["bản ghi đối chiếu"] = len(dataset.injected)
    evidence["loại lỗi"] = len(DEFECTS)
    evidence["chỉ form chặn, CSDL không chặn"] = ", ".join(sorted(FORM_ONLY))


@pytest.mark.case(
    group=INTEGRITY,
    title="Quét toàn bộ CSDL: SKU, tên, giá, tồn kho, khóa ngoại",
    advice="Sửa các dòng có id được liệt kê, rồi tìm đoạn mã đã ghi chúng.",
)
def test_database_audit_finds_nothing(db, dataset, evidence):
    with connection.cursor() as cursor:
        found = audit_database(cursor)
    if found:
        raise AppMismatch(f"Dòng sai: { {name: ids[:5] for name, ids in found.items()} }")
    evidence["bản ghi đối chiếu"] = sum(len(p.variants) for p in dataset.products)
    evidence["phép quét"] = len(AUDITS)
