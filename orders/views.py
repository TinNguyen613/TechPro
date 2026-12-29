"""Views for the orders app (no business logic here)."""

import uuid

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from cart.selectors import get_summary
from cart.views import SESSION_KEY as CART_KEY

from . import selectors, services
from .delivery import estimate_delivery
from .forms import CheckoutForm, TrackOrderForm, VnpayResultForm
from .models import Order

# Codes of the orders this visitor may open; order pages show personal details.
ORDERS_KEY = "order_codes"

BANK_ACCOUNT = {
    "bank": "Ngân hàng giả lập (demo)",
    "number": "0000 0000 0000",
    "holder": "TECHPRO DEMO",
}


@never_cache  # going back must fetch a page with a new idempotency key
@require_http_methods(["GET", "POST"])
def checkout(request):
    cart_id = request.session.get(CART_KEY)
    user = request.user if request.user.is_authenticated else None
    if request.method == "POST":
        form = CheckoutForm(request.POST)
        if form.is_valid():
            try:
                order = services.place_order(
                    cart_id=cart_id, user=user, **form.cleaned_data
                )
            except services.OrderError as error:
                messages.error(request, str(error))
                return redirect("cart:detail")
            _remember_order(request, order)
            if order.payment_method == Order.PaymentMethod.VNPAY:
                return redirect("orders:vnpay", order.code)
            return redirect("orders:detail", order.code)
        if "idempotency_key" in form.errors:
            messages.error(request, "Phiên thanh toán đã hết hạn, hãy thử lại.")
            return redirect("orders:checkout")
    else:
        defaults = selectors.checkout_defaults(user) if user else {}
        form = CheckoutForm(initial={**defaults, "idempotency_key": uuid.uuid4()})

    summary = get_summary(cart_id)
    if summary is None or not summary.can_checkout:
        # The cart page explains what is wrong.
        return redirect("cart:detail")
    return render(
        request,
        "orders/checkout.html",
        {
            "form": form,
            "summary": summary,
            "delivery": estimate_delivery(summary.cart.region, timezone.localdate()),
        },
    )


@never_cache
def order_detail(request, code):
    order = _get_own_order(request, code)
    return render(
        request,
        "orders/order_detail.html",
        {
            "order": order,
            "bank_account": BANK_ACCOUNT,
            "timeline": selectors.timeline(order),
            "delivery": estimate_delivery(order.region, timezone.localdate(order.created_at)),
        },
    )


@never_cache
def invoice(request, code):
    order = _get_own_order(request, code)
    if order.status == Order.Status.CANCELLED:
        return redirect("orders:detail", order.code)
    return render(request, "orders/invoice.html", {"order": order})


@never_cache
@require_http_methods(["GET", "POST"])
def track(request):
    # POST keeps the phone number or email out of the URL and the server log.
    form = TrackOrderForm(request.POST or None)
    if form.is_valid():
        order = selectors.find_order(**form.cleaned_data)
        if order:
            _remember_order(request, order)
            return redirect("orders:detail", order.code)
        # One message for both cases, so it does not reveal which codes exist.
        form.add_error(None, "Không tìm thấy đơn hàng khớp với thông tin đã nhập.")
    return render(request, "orders/track.html", {"form": form})


@never_cache
@require_http_methods(["GET", "POST"])
def vnpay(request, code):
    """Stand-in for the VNPay gateway: the visitor picks the outcome."""
    order = _get_own_order(request, code)
    if request.method == "POST":
        form = VnpayResultForm(request.POST)
        if form.is_valid():
            success = form.cleaned_data["result"] == "success"
            try:
                services.record_vnpay_result(order_id=order.pk, success=success)
            except services.OrderError as error:
                messages.error(request, str(error))
            return redirect("orders:detail", order.code)
    if order.payment_method != Order.PaymentMethod.VNPAY or not order.awaiting_payment:
        return redirect("orders:detail", order.code)
    return render(request, "orders/vnpay.html", {"order": order})


def _remember_order(request, order):
    codes = request.session.get(ORDERS_KEY, [])
    if order.code not in codes:
        request.session[ORDERS_KEY] = [*codes, order.code]


def _get_own_order(request, code):
    order = selectors.get_order(code)
    if order is not None:
        is_owner = request.user.is_authenticated and order.user_id == request.user.pk
        if is_owner or code in request.session.get(ORDERS_KEY, []):
            return order
    raise Http404("Không tìm thấy đơn hàng.")
