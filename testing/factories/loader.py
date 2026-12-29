"""Writes the valid part of a dataset into the test database, and reads it back."""

from contextlib import contextmanager

from django.conf import settings
from django.db import connection, transaction

from catalog.models import Brand, Category, Product, ProductVariant
from pricing.models import VariantCost
from testing.config import DB_PREFIX

BATCH = 2_000


def require_test_database():
    name = connection.settings_dict["NAME"]
    if not name.removeprefix("test_").startswith(DB_PREFIX) or name == settings.REAL_DATABASE:
        raise RuntimeError(f"Từ chối ghi vào {name}: đây không phải CSDL kiểm thử.")


@contextmanager
def _own_created_at():
    """Let the generator, not the clock, decide when products were created."""
    field = Product._meta.get_field("created_at")
    field.auto_now_add = False
    try:
        yield
    finally:
        field.auto_now_add = True


def load(dataset):
    """Replace the catalog of the test database with the dataset."""
    require_test_database()
    with transaction.atomic(), _own_created_at():
        with connection.cursor() as cursor:
            cursor.execute(
                "TRUNCATE catalog_product, catalog_productvariant, catalog_category,"
                " catalog_brand RESTART IDENTITY CASCADE"
            )
        categories = {}
        for record in dataset.categories:
            categories[record.slug] = Category.objects.create(
                slug=record.slug, name=record.name, parent=categories.get(record.parent)
            )
        brands = {
            record.slug: Brand.objects.create(slug=record.slug, name=record.name)
            for record in dataset.brands
        }
        for start in range(0, len(dataset.products), BATCH):
            records = dataset.products[start : start + BATCH]
            products = Product.objects.bulk_create(
                Product(
                    slug=r.slug,
                    name=r.name,
                    category=categories[r.category],
                    brand=brands[r.brand],
                    description=r.description,
                    is_active=r.is_active,
                    created_at=r.created_at,
                )
                for r in records
            )
            variants = [
                (
                    ProductVariant(
                        product=product,
                        sku=v.sku,
                        name=v.name,
                        list_price=v.list_price,
                        sale_price=v.sale_price,
                        on_hand=v.on_hand,
                        reserved=v.reserved,
                        is_active=v.is_active,
                    ),
                    v.cost_price,
                )
                for product, record in zip(products, records)
                for v in record.variants
            ]
            ProductVariant.objects.bulk_create(variant for variant, _ in variants)
            VariantCost.objects.bulk_create(
                VariantCost(variant=variant, cost_price=cost) for variant, cost in variants
            )
    with connection.cursor() as cursor:
        # The planner needs fresh statistics after a bulk load.
        cursor.execute("ANALYZE")


def stored_rows():
    """Every variant in the database with its product, batch by batch."""
    return (
        ProductVariant.objects.order_by("pk")
        .values_list(
            "product__slug", "product__name", "product__category__slug", "product__brand__slug",
            "product__description", "product__is_active", "product__created_at",
            "sku", "name", "list_price", "sale_price", "cost__cost_price", "on_hand", "reserved",
            "is_active",
        )
        .iterator(chunk_size=BATCH)
    )  # fmt: skip


def expected_rows(dataset):
    return [
        (
            p.slug, p.name, p.category, p.brand, p.description, p.is_active, p.created_at,
            v.sku, v.name, v.list_price, v.sale_price, v.cost_price, v.on_hand, v.reserved,
            v.is_active,
        )
        for p in dataset.products
        for v in p.variants
    ]  # fmt: skip
