"""Views for the cart app (no business logic here)."""

from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from orders.models import Region
from orders.pricing import SHIPPING_FEES

from . import selectors, services
from .forms import AddItemForm, DiscountForm, QuantityForm, RegionForm

SESSION_KEY = "cart_id"


def cart_detail(request):
    return render(
        request,
        "cart/cart.html",
        {
            "summary": selectors.get_summary(request.session.get(SESSION_KEY)),
            "regions": [(region.value, region.label, SHIPPING_FEES[region]) for region in Region],
        },
    )


@require_POST
def add(request):
    form = AddItemForm(request.POST)
    if form.is_valid():
        try:
            cart = services.add_item(
                cart_id=request.session.get(SESSION_KEY), **form.cleaned_data
            )
        except services.CartError as error:
            messages.error(request, str(error))
        else:
            request.session[SESSION_KEY] = cart.pk
            messages.success(request, "Đã thêm vào giỏ hàng.")
            return redirect("cart:detail")
    else:
        messages.error(request, _first_error(form))
    return redirect(_safe_next(request))


@require_POST
def update(request, item_id):
    return _change(request, services.set_quantity, QuantityForm(request.POST), item_id=item_id)


@require_POST
def remove(request, item_id):
    return _change(request, services.remove_item, item_id=item_id)


@require_POST
def apply_discount(request):
    return _change(request, services.apply_discount, DiscountForm(request.POST))


@require_POST
def remove_discount(request):
    return _change(request, services.remove_discount)


@require_POST
def set_region(request):
    return _change(request, services.set_region, RegionForm(request.POST))


def _change(request, service, form=None, **kwargs):
    """Run one cart service with the form's data, then go back to the cart."""
    if form is not None and not form.is_valid():
        messages.error(request, _first_error(form))
        return redirect("cart:detail")
    data = form.cleaned_data if form is not None else {}
    try:
        service(cart_id=request.session.get(SESSION_KEY), **data, **kwargs)
    except services.CartError as error:
        messages.error(request, str(error))
    return redirect("cart:detail")


def _first_error(form):
    return next(iter(form.errors.values()))[0]


def _safe_next(request):
    url = request.POST.get("next", "")
    if url_has_allowed_host_and_scheme(url, allowed_hosts={request.get_host()}):
        return url
    return reverse("cart:detail")
