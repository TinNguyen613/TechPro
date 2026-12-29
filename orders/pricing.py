"""The only place where cart and order amounts are computed."""

from dataclasses import dataclass

from .models import DiscountCode, Region


SHIPPING_FEES = {Region.NORTH: 40000, Region.CENTRAL: 25000, Region.SOUTH: 35000}


@dataclass(frozen=True)
class Quote:
    subtotal: int
    discount: int
    shipping_fee: int
    total: int
    discount_error: str = ""  # why the given code was not applied


def calculate(lines, *, region, discount_code=None):
    """Price `lines`, an iterable of (unit_price, quantity), in whole VND."""
    subtotal = sum(unit_price * quantity for unit_price, quantity in lines)
    discount, error = _discount(discount_code, subtotal)
    shipping_fee = SHIPPING_FEES[region] if subtotal else 0
    return Quote(
        subtotal=subtotal,
        discount=discount,
        shipping_fee=shipping_fee,
        total=subtotal - discount + shipping_fee,
        discount_error=error,
    )


def _discount(code, subtotal):
    if code is None:
        return 0, ""
    if not code.is_active:
        return 0, f"Mã {code.code} đã hết hiệu lực."
    if subtotal < code.min_subtotal:
        minimum = f"{code.min_subtotal:,}".replace(",", ".")
        return 0, f"Mã {code.code} chỉ áp dụng cho đơn từ {minimum}đ."
    if code.kind == DiscountCode.Kind.PERCENT:
        amount = subtotal * code.value // 100
    else:
        amount = code.value
    if code.max_discount is not None:
        amount = min(amount, code.max_discount)
    return min(amount, subtotal), ""
