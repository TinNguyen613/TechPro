"""Demo costs, worked back from the shop prices so the table looks plausible."""

from decimal import Decimal

from catalog.models import ProductVariant

from .markup import default_markup, round_vnd
from .models import PricingConfiguration
from .selectors import get_configuration
from .services import add_missing_costs

DEMO_VAT = Decimal(10)  # an example only; the shop must check the rate of each product


def seed_costs():
    PricingConfiguration.objects.get_or_create(pk=1, defaults={"shipping_vat_rate": DEMO_VAT})
    configuration = get_configuration()
    return add_missing_costs(
        (variant, {"cost_price": _demo_cost(variant.sale_price, configuration), "vat_rate": DEMO_VAT})
        for variant in ProductVariant.objects.order_by("pk")
    )


def _demo_cost(sale_price, configuration):
    before_vat = Decimal(sale_price) * 100 / (100 + DEMO_VAT)
    markup = default_markup(before_vat / Decimal("1.22"), configuration)
    return max(round_vnd(before_vat * 100 / (100 + markup) / 1000) * 1000, Decimal(1000))
