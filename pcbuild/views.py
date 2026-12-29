"""Views for the pcbuild app (no business logic here)."""

from urllib.parse import urlencode

from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from cart.views import SESSION_KEY as CART_KEY

from . import selectors, services
from .sample_builds import SAMPLE_BUILDS


def builder(request):
    return render(
        request,
        "pcbuild/builder.html",
        {
            "build": selectors.get_build(_skus(request.GET)),
            "samples": [(label, urlencode(skus)) for label, skus in SAMPLE_BUILDS],
        },
    )


@require_POST
def add_to_cart(request):
    skus = _skus(request.POST)
    try:
        cart = services.add_build_to_cart(cart_id=request.session.get(CART_KEY), skus=skus)
    except services.BuildError as error:
        messages.error(request, str(error))
        return redirect(f"{reverse('pcbuild:builder')}?{urlencode(skus)}")
    request.session[CART_KEY] = cart.pk
    messages.success(request, "Đã thêm cả cấu hình vào giỏ hàng.")
    return redirect("cart:detail")


def _skus(data):
    return {name: data[name] for name in selectors.SLOTS if data.get(name)}
