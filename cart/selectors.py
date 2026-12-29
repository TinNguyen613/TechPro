"""Read-only queries for the cart app."""

from dataclasses import dataclass

from django.db.models import Sum

from orders import pricing

from .models import MAX_QUANTITY, Cart, CartItem


@dataclass(frozen=True)
class Line:
    item: CartItem
    line_total: int
    max_quantity: int
    problem: str  # why this line cannot be bought as it stands, or ""


@dataclass(frozen=True)
class CartSummary:
    cart: Cart
    lines: list
    quote: pricing.Quote

    @property
    def has_problem(self):
        return any(line.problem for line in self.lines)

    @property
    def can_checkout(self):
        return bool(self.lines) and not self.has_problem and not self.quote.discount_error


def get_summary(cart_id):
    """The cart with current prices, stock warnings and totals; None if there is no cart."""
    cart = Cart.objects.select_related("discount_code").filter(pk=cart_id).first()
    if cart is None:
        return None
    items = list(cart.items.select_related("variant__product__category"))
    return CartSummary(cart=cart, lines=[_line(item) for item in items], quote=quote(cart, items))


def quote(cart, items):
    return pricing.calculate(
        [(item.variant.sale_price, item.quantity) for item in items],
        region=cart.region,
        discount_code=cart.discount_code,
    )


def count_items(cart_id):
    if cart_id is None:
        return 0
    return CartItem.objects.filter(cart=cart_id).aggregate(total=Sum("quantity"))["total"] or 0


def stock_problem(variant, quantity):
    """Explain why `quantity` of `variant` cannot be bought, or return ""."""
    if not (variant.is_active and variant.product.is_active):
        return "Sản phẩm này đã ngừng bán."
    if variant.available <= 0:
        return "Sản phẩm này đã hết hàng."
    if quantity > variant.available:
        return f"Chỉ còn {variant.available} sản phẩm trong kho."
    if quantity > MAX_QUANTITY:
        return f"Mỗi sản phẩm chỉ được mua tối đa {MAX_QUANTITY}."
    return ""


def _line(item):
    variant = item.variant
    return Line(
        item=item,
        line_total=variant.sale_price * item.quantity,
        max_quantity=min(variant.available, MAX_QUANTITY),
        problem=stock_problem(variant, item.quantity),
    )
