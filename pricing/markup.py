"""How a cost becomes a selling price. Decimal only, never float."""

from decimal import ROUND_HALF_UP, Decimal


def round_vnd(amount):
    return Decimal(amount).quantize(Decimal(1), rounding=ROUND_HALF_UP)


def default_markup(cost, configuration):
    """Below the first limit, between the two (both included), above the second."""
    if cost < configuration.low_limit:
        return Decimal(configuration.low_markup)
    if cost <= configuration.high_limit:
        return Decimal(configuration.middle_markup)
    return Decimal(configuration.high_markup)


def selling_price(cost, markup_percent):
    """cost x (1 + markup / 100), before VAT, rounded to the nearest dong."""
    return round_vnd(Decimal(cost) * (100 + Decimal(markup_percent)) / 100)


def price_with_vat(price, vat_rate):
    return round_vnd(Decimal(price) * (100 + Decimal(vat_rate)) / 100)
