"""Read-only queries for the pcbuild app."""

from dataclasses import dataclass

from cart.selectors import stock_problem
from catalog.models import ProductVariant
from orders.models import Region
from orders.pricing import calculate

from .compatibility import ERROR, Check, check_build

# Slot name, which is also the category slug, and its label.
SLOTS = {
    "cpu": "CPU",
    "mainboard": "Mainboard",
    "ram": "RAM",
    "ssd": "SSD",
    "gpu": "Card đồ họa",
    "psu": "Nguồn",
    "case": "Vỏ case",
}


@dataclass(frozen=True)
class Slot:
    name: str
    label: str
    options: list
    selected: ProductVariant | None
    problem: str  # why the selected part cannot be bought, or ""


@dataclass(frozen=True)
class Build:
    slots: list[Slot]
    checks: list[Check]
    total: int

    @property
    def parts(self):
        return [slot.selected for slot in self.slots if slot.selected]

    @property
    def is_complete(self):
        return len(self.parts) == len(self.slots)

    @property
    def error_count(self):
        return sum(check.status == ERROR for check in self.checks)

    @property
    def has_stock_problem(self):
        return any(slot.problem for slot in self.slots)

    @property
    def can_add(self):
        return self.is_complete and not self.error_count and not self.has_stock_problem


def get_build(skus):
    """The build for `skus`, a dict of slot name to SKU. Unknown SKUs are ignored."""
    options = {name: [] for name in SLOTS}
    variants = (
        ProductVariant.objects.filter(
            is_active=True, product__is_active=True, product__category__slug__in=SLOTS
        )
        .select_related("product__category")
        .order_by("product__name", "pk")
    )
    for variant in variants:
        options[variant.product.category.slug].append(variant)

    slots = []
    for name, label in SLOTS.items():
        selected = next((v for v in options[name] if v.sku == skus.get(name)), None)
        problem = stock_problem(selected, 1) if selected else ""
        slots.append(Slot(name, label, options[name], selected, problem))

    chosen = {slot.name: slot.selected for slot in slots if slot.selected}
    prices = [(variant.sale_price, 1) for variant in chosen.values()]
    return Build(
        slots=slots,
        checks=check_build({name: variant.specs for name, variant in chosen.items()}),
        # Shipping depends on the cart, so only the subtotal is meaningful here.
        total=calculate(prices, region=Region.CENTRAL).subtotal,
    )
