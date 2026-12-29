"""All writes for the catalog app."""

from django.db import transaction

from .models import Brand, Category, Product, ProductVariant


def upsert_category(*, slug, name, parent=None):
    category, _ = Category.objects.update_or_create(
        slug=slug, defaults={"name": name, "parent": parent}
    )
    return category


def upsert_brand(*, slug, name):
    brand, _ = Brand.objects.update_or_create(slug=slug, defaults={"name": name})
    return brand


@transaction.atomic
def upsert_product(*, slug, category, brand, name, description, variants):
    """Create or update a product and its variants, matched by slug and SKU."""
    product, _ = Product.objects.update_or_create(
        slug=slug,
        defaults={
            "category": category,
            "brand": brand,
            "name": name,
            "description": description,
            "is_active": True,
        },
    )
    for data in variants:
        fields = {key: value for key, value in data.items() if key != "sku"}
        ProductVariant.objects.update_or_create(
            sku=data["sku"],
            defaults={**fields, "product": product, "reserved": 0, "is_active": True},
        )
    return product


def lock_variants(variant_ids):
    """Lock stock rows in ascending id order, so two writers can never deadlock."""
    variants = (
        ProductVariant.objects.select_for_update(of=("self",))
        .select_related("product")
        .filter(pk__in=variant_ids)
        .order_by("pk")
    )
    return {variant.pk: variant for variant in variants}
