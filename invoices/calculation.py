"""The only place where invoice amounts are computed. Decimal only, never float."""

from dataclasses import dataclass
from decimal import Decimal

from pricing.markup import round_vnd

UNIT_PRICE_STEP = Decimal("0.0001")


class CalculationError(Exception):
    pass


@dataclass(frozen=True)
class LineAmounts:
    unit_price: Decimal  # before VAT
    amount: Decimal  # quantity x unit price
    discount: Decimal
    taxable: Decimal
    vat: Decimal
    total: Decimal


@dataclass(frozen=True)
class Totals:
    goods_total: Decimal
    discount: Decimal
    taxable_total: Decimal
    vat_total: Decimal
    grand_total: Decimal


def calculate(lines, *, discount=Decimal(0), includes_vat):
    """Amounts of `lines`, an iterable of (quantity, price, vat_rate or None).

    The discount is shared between lines in proportion to their value, because
    each line may have its own VAT rate.

    With `includes_vat` the prices and discount already contain VAT, as on the
    shop. The tax is then taken out of them, so the total stays exactly what
    the customer paid; the VAT may differ by 1 dong from taxable x rate.
    """
    lines = list(lines)
    values = [round_vnd(quantity * price) for quantity, price, _ in lines]
    results = []
    for (quantity, price, rate), value, share in zip(
        lines, values, _share(Decimal(discount), values)
    ):
        rate = Decimal(rate or 0)
        payable = value - share
        if includes_vat:
            amount = _without_vat(value, rate)
            taxable = _without_vat(payable, rate)
            vat = payable - taxable
            unit_price = (amount / quantity).quantize(UNIT_PRICE_STEP)
        else:
            amount, taxable, unit_price = value, payable, Decimal(price)
            vat = round_vnd(taxable * rate / 100)
        results.append(
            LineAmounts(unit_price, amount, amount - taxable, taxable, vat, taxable + vat)
        )

    def total(name):
        return sum((getattr(line, name) for line in results), Decimal(0))

    return results, Totals(
        total("amount"), total("discount"), total("taxable"), total("vat"), total("total")
    )


def _without_vat(value, rate):
    return round_vnd(value * 100 / (100 + rate))


def _share(discount, values):
    """Split `discount` by value into whole dong that add up exactly."""
    if not discount:
        return [Decimal(0)] * len(values)
    total = sum(values)
    if discount < 0 or discount > total or min(values) < 0:
        raise CalculationError("Chiết khấu phải từ 0 đến bằng tổng tiền hàng.")
    exact = [discount * value / total for value in values]
    shares = [part.to_integral_value(rounding="ROUND_FLOOR") for part in exact]
    by_remainder = sorted(range(len(values)), key=lambda i: shares[i] - exact[i])
    for index in by_remainder[: int(discount - sum(shares))]:
        shares[index] += 1
    return shares
