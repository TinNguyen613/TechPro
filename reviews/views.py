"""Views for the reviews app (no business logic here)."""

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.http import require_POST

from catalog.models import Product

from . import services
from .forms import ReviewForm


@require_POST
def submit(request, slug):
    product = get_object_or_404(Product, slug=slug, is_active=True)
    product_url = reverse("catalog:product_detail", args=[product.slug])
    if not request.user.is_authenticated:
        return redirect_to_login(product_url)
    form = ReviewForm(request.POST)
    if form.is_valid():
        try:
            services.submit_review(user=request.user, product=product, **form.cleaned_data)
        except services.ReviewError as error:
            messages.error(request, str(error))
        else:
            messages.success(request, "Đã lưu đánh giá của bạn.")
    else:
        messages.error(request, next(iter(form.errors.values()))[0])
    return redirect(f"{product_url}#danh-gia")
