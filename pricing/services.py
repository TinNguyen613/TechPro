"""All writes for the pricing app."""

from django.db import transaction

from catalog.services import lock_variants

from .markup import price_with_vat
from .models import VariantCost
from .selectors import get_configuration


class PricingError(Exception):
    """The price table cannot be saved; the message is shown to the admin."""


@transaction.atomic
def save_price_table(*, rows, user):
    """Store the whole table. `rows` maps a variant id to its fields.

    A product taken out of the table is only switched off, so its cost history
    in the database is not lost.
    """
    for variant_id, fields in rows.items():
        VariantCost.objects.update_or_create(
            variant_id=variant_id, defaults={**fields, "is_active": True, "updated_by": user}
        )
    VariantCost.objects.filter(is_active=True).exclude(variant__in=rows).update(
        is_active=False, updated_by=user
    )


@transaction.atomic
def publish_prices(*, variant_ids, user):
    """Copy planned prices, VAT included, to the shop. Returns how many changed."""
    configuration = get_configuration()
    variants = lock_variants(variant_ids)
    costs = VariantCost.objects.filter(variant__in=variants, is_active=True)
    changed = 0
    for cost in costs:
        variant = variants[cost.variant_id]
        if cost.vat_rate is None:
            raise PricingError(f"{variant}: chưa có thuế suất VAT.")
        price = int(price_with_vat(cost.planned_price(configuration), cost.vat_rate))
        if price == variant.sale_price:
            continue
        variant.sale_price = price
        # The shop never sells above its list price.
        variant.list_price = max(variant.list_price, price)
        variant.save(update_fields=["sale_price", "list_price"])
        changed += 1
    return changed


def add_missing_costs(rows):
    """Demo data: add rows without touching the ones an admin already entered."""
    created = 0
    for variant, fields in rows:
        created += VariantCost.objects.get_or_create(variant=variant, defaults=fields)[1]
    return created
