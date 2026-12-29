"""All writes for the orders app."""

import secrets
from collections import Counter

from django.db import IntegrityError, transaction
from django.utils import timezone

from cart.models import Cart
from cart.selectors import quote, stock_problem
from cart.services import empty_cart
from catalog.services import lock_variants
from pricing.selectors import cost_snapshot

from .models import DiscountCode, Order, OrderItem, OrderStatusEvent
from .pricing import calculate

ALLOWED_TRANSITIONS = {
    Order.Status.PENDING: (Order.Status.CONFIRMED, Order.Status.CANCELLED),
    Order.Status.CONFIRMED: (Order.Status.SHIPPING, Order.Status.CANCELLED),
    Order.Status.SHIPPING: (Order.Status.DELIVERED,),
    Order.Status.DELIVERED: (),
    Order.Status.CANCELLED: (),
}

# No 0/O or 1/I, so a code can be read aloud and typed back.
CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


class OrderError(Exception):
    """The order or payment cannot go ahead; the message is shown to the customer."""


class InvalidTransition(Exception):
    pass


def upsert_discount_code(*, code, **fields):
    discount, _ = DiscountCode.objects.update_or_create(code=code, defaults=fields)
    return discount


def place_order(
    *, cart_id, idempotency_key, full_name, phone, email, address, payment_method, user=None
):
    """Turn the cart into an order, taking its items out of stock.

    Sending the same (email, idempotency_key) again returns the first order.
    """
    email = email.lower()
    customer = {
        "full_name": full_name,
        "phone": phone,
        "email": email,
        "address": address,
        "payment_method": payment_method,
        "user": user,
    }
    try:
        return _place_order(cart_id, str(idempotency_key), customer)
    except IntegrityError:
        # The same key arrived at the same time through another cart.
        existing = _find_order(email, idempotency_key)
        if existing is None:
            raise
        return existing


@transaction.atomic
def _place_order(cart_id, idempotency_key, customer):
    # Locking the cart first makes a double click wait here, then find the order.
    cart = Cart.objects.select_for_update().filter(pk=cart_id).first()
    existing = _find_order(customer["email"], idempotency_key)
    if existing:
        return existing
    items = list(cart.items.all()) if cart else []
    if not items:
        raise OrderError("Giỏ hàng đang trống.")

    variants = lock_variants([item.variant_id for item in items])
    for item in items:
        item.variant = variants[item.variant_id]
        problem = stock_problem(item.variant, item.quantity)
        if problem:
            raise OrderError(f"{item.variant}: {problem}")

    amounts = quote(cart, items)
    if amounts.discount_error:
        raise OrderError(amounts.discount_error)

    order = Order.objects.create(
        code=_new_code(),
        idempotency_key=idempotency_key,
        region=cart.region,
        discount_code=cart.discount_code,
        subtotal=amounts.subtotal,
        discount=amounts.discount,
        shipping_fee=amounts.shipping_fee,
        total=amounts.total,
        **customer,
    )
    _create_items(order, [(item.variant, item.quantity) for item in items])
    for item in items:
        item.variant.on_hand -= item.quantity
        item.variant.save(update_fields=["on_hand"])
    OrderStatusEvent.objects.create(order=order, status=order.status)
    empty_cart(cart)
    return order


@transaction.atomic
def record_vnpay_result(*, order_id, success):
    """Store the simulated gateway's answer. Repeated answers change nothing.

    Once paid, an order stays paid; a failed payment may be tried again.
    """
    order = Order.objects.select_for_update().get(pk=order_id)
    if order.payment_method != Order.PaymentMethod.VNPAY:
        raise OrderError("Đơn này không thanh toán qua VNPay.")
    if order.payment_status == Order.PaymentStatus.PAID:
        return order
    if order.status == Order.Status.CANCELLED:
        raise OrderError("Đơn đã hủy nên không thể thanh toán.")
    order.payment_status = Order.PaymentStatus.PAID if success else Order.PaymentStatus.FAILED
    order.save(update_fields=["payment_status"])
    return order


@transaction.atomic
def confirm_bank_transfer(*, order_id):
    """Staff saw the money arrive. Confirming again changes nothing."""
    order = Order.objects.select_for_update().get(pk=order_id)
    if order.payment_method != Order.PaymentMethod.BANK:
        raise OrderError("Đơn này không thanh toán bằng chuyển khoản.")
    if order.status == Order.Status.CANCELLED:
        raise OrderError("Đơn đã hủy nên không thể xác nhận tiền.")
    order.payment_status = Order.PaymentStatus.PAID
    order.save(update_fields=["payment_status"])
    return order


def next_statuses(order):
    """Statuses the order may move to now. An unpaid prepaid order can only be cancelled."""
    statuses = ALLOWED_TRANSITIONS[order.status]
    if order.awaiting_payment:
        return tuple(status for status in statuses if status == Order.Status.CANCELLED)
    return statuses


@transaction.atomic
def change_status(*, order_id, new_status):
    """Move an order to `new_status`; cancelling puts its items back in stock."""
    order = Order.objects.select_for_update().get(pk=order_id)
    if new_status not in next_statuses(order):
        raise InvalidTransition(f"{order.status} -> {new_status}")

    if new_status == Order.Status.CANCELLED:
        _restock(order)
    if new_status == Order.Status.DELIVERED:
        # Cash is collected on delivery; other orders are already paid by now.
        order.payment_status = Order.PaymentStatus.PAID

    order.status = new_status
    order.save(update_fields=["status", "payment_status"])
    OrderStatusEvent.objects.create(order=order, status=new_status)
    return order


def _restock(order):
    quantities = Counter()
    for item in order.items.all():
        quantities[item.variant_id] += item.quantity
    for variant in lock_variants(quantities).values():
        variant.on_hand += quantities[variant.pk]
        variant.save(update_fields=["on_hand"])


def _find_order(email, idempotency_key):
    return Order.objects.filter(email=email, idempotency_key=str(idempotency_key)).first()


def _new_code():
    suffix = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
    return f"TP{timezone.localdate():%y%m%d}{suffix}"


@transaction.atomic
def record_past_order(*, code, lines, events, paid, region, **customer):
    """Store a backdated demo order unless its code exists; return whether it was added.

    Stock is untouched: the seeded stock is what is left after these sales.
    """
    if Order.objects.filter(code=code).exists():
        return False
    amounts = calculate([(v.sale_price, quantity) for v, quantity in lines], region=region)
    order = Order.objects.create(
        code=code,
        idempotency_key=code,
        region=region,
        status=events[-1][0],
        payment_status=Order.PaymentStatus.PAID if paid else Order.PaymentStatus.UNPAID,
        subtotal=amounts.subtotal,
        discount=amounts.discount,
        shipping_fee=amounts.shipping_fee,
        total=amounts.total,
        **customer,
    )
    _create_items(order, lines)
    # auto_now_add ignores given values, so the dates are set afterwards.
    Order.objects.filter(pk=order.pk).update(created_at=events[0][1])
    for status, happened_at in events:
        event = OrderStatusEvent.objects.create(order=order, status=status)
        OrderStatusEvent.objects.filter(pk=event.pk).update(created_at=happened_at)
    return True


def _create_items(order, lines):
    """Copy names and prices as they are now; later catalogue edits must not matter."""
    costs = cost_snapshot([variant.pk for variant, _ in lines])
    OrderItem.objects.bulk_create(
        OrderItem(
            order=order,
            variant=variant,
            product_name=variant.product.name,
            variant_name=variant.name,
            sku=variant.sku,
            unit_price=variant.sale_price,
            quantity=quantity,
            line_total=variant.sale_price * quantity,
            **dict(zip(("cost_price", "markup_percent"), costs.get(variant.pk, ()))),
        )
        for variant, quantity in lines
    )
