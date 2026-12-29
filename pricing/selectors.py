"""Read-only queries for the pricing app."""

from catalog.models import ProductVariant

from .models import PricingConfiguration, VariantCost


def get_configuration():
    return PricingConfiguration.objects.first() or PricingConfiguration(pk=1)


def price_table():
    """Active rows, each with its computed `markup`, `price` and `amount`."""
    configuration = get_configuration()
    rows = list(
        VariantCost.objects.filter(is_active=True).select_related("variant__product__category")
    )
    for row in rows:
        row.markup = row.effective_markup(configuration)
        row.price = row.planned_price(configuration)
        row.amount = row.price * row.quantity
    return rows


def variants_outside_table():
    return ProductVariant.objects.select_related("product__category").exclude(
        cost__is_active=True
    )


def costs_for(variant_ids):
    """{variant id: row} for the variants that are in the price table."""
    rows = VariantCost.objects.filter(variant__in=variant_ids, is_active=True)
    return {row.variant_id: row for row in rows}


def cost_snapshot(variant_ids):
    """{variant id: (cost, markup)} as of now, to be stored with a sale."""
    configuration = get_configuration()
    return {
        variant_id: (row.cost_price, row.effective_markup(configuration))
        for variant_id, row in costs_for(variant_ids).items()
    }
