"""All writes for the cart app.

Every change locks the cart row first, so two requests from the same visitor
are applied one after the other.
"""

from django.db import transaction

from catalog.models import ProductVariant
from orders.models import DiscountCode

from .models import Cart, CartItem
from .selectors import quote, stock_problem


class CartError(Exception):
    """A change the visitor can fix; the message is shown to them."""


@transaction.atomic
def add_item(*, cart_id, sku, quantity):
    """Add to the cart, creating it when needed, and return the cart."""
    variant = ProductVariant.objects.select_related("product").filter(sku=sku).first()
    if variant is None:
        raise CartError("Sản phẩm không tồn tại.")
    cart = Cart.objects.select_for_update().filter(pk=cart_id).first() or Cart.objects.create()
    item = cart.items.filter(variant=variant).first() or CartItem(
        cart=cart, variant=variant, quantity=0
    )
    already = item.quantity
    item.quantity += quantity
    problem = stock_problem(variant, item.quantity)
    if problem:
        raise CartError(f"{problem} Giỏ đã có {already}." if already else problem)
    item.save()
    return cart


@transaction.atomic
def set_quantity(*, cart_id, item_id, quantity):
    item = _get_item(_lock_cart(cart_id), item_id)
    problem = stock_problem(item.variant, quantity)
    if problem:
        raise CartError(problem)
    item.quantity = quantity
    item.save(update_fields=["quantity"])


@transaction.atomic
def remove_item(*, cart_id, item_id):
    _get_item(_lock_cart(cart_id), item_id).delete()


@transaction.atomic
def apply_discount(*, cart_id, code):
    cart = _lock_cart(cart_id)
    cart.discount_code = DiscountCode.objects.filter(code__iexact=code).first()
    if cart.discount_code is None:
        raise CartError("Mã giảm giá không tồn tại.")
    error = quote(cart, cart.items.select_related("variant")).discount_error
    if error:
        raise CartError(error)
    cart.save(update_fields=["discount_code"])


@transaction.atomic
def remove_discount(*, cart_id):
    cart = _lock_cart(cart_id)
    cart.discount_code = None
    cart.save(update_fields=["discount_code"])


@transaction.atomic
def set_region(*, cart_id, region):
    cart = _lock_cart(cart_id)
    cart.region = region
    cart.save(update_fields=["region"])


def _lock_cart(cart_id):
    cart = Cart.objects.select_for_update().filter(pk=cart_id).first()
    if cart is None:
        raise CartError("Giỏ hàng đang trống.")
    return cart


def _get_item(cart, item_id):
    item = cart.items.select_related("variant__product").filter(pk=item_id).first()
    if item is None:
        raise CartError("Sản phẩm không còn trong giỏ.")
    return item


def empty_cart(cart):
    """Clear a cart that has just been ordered. The caller holds its lock."""
    cart.items.all().delete()
    cart.discount_code = None
    cart.save(update_fields=["discount_code"])
