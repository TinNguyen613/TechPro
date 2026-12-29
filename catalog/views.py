"""Views for the catalog app (no business logic here)."""

from django.core.paginator import Paginator
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from cart.models import MAX_QUANTITY
from orders.selectors import best_sellers
from reviews.forms import ReviewForm
from reviews.selectors import has_received, product_reviews, review_of

from . import selectors
from .forms import ProductFilterForm
from .models import Product, find_photo
from .specs import spec_rows

PAGE_SIZE = 12
HOME_DEALS = 6
FAVORITES_KEY = "favorites"
MAX_FAVORITES = 100
BUILDER_PHOTOS = ["amd-ryzen-5-5600", "msi-mag-b650-tomahawk-wifi", "asus-dual-rtx-4060-oc-8gb"]
PRINTER_PHOTOS = ["hp-laserjet-m211dw", "epson-ecotank-l3250", "muc-epson-003"]

# (label, price_min, price_max)
PRICE_RANGES = [
    ("Dưới 500K", None, "500000"),
    ("500K - 2 triệu", "500000", "2000000"),
    ("2 - 5 triệu", "2000000", "5000000"),
    ("Trên 5 triệu", "5000000", None),
]


def home(request):
    return render(
        request,
        "catalog/home.html",
        {
            "deals": selectors.list_products()[:HOME_DEALS],
            "best_seller_ids": best_sellers(),
            "builder_photos": [find_photo("products", slug) for slug in BUILDER_PHOTOS],
            "printer_photos": [find_photo("products", slug) for slug in PRINTER_PHOTOS],
        },
    )


def favorites(request):
    saved = request.session.get(FAVORITES_KEY, [])
    return render(
        request, "catalog/favorites.html", {"products": selectors.list_products().filter(pk__in=saved)}
    )


@require_POST
def toggle_favorite(request, slug):
    """Remember or forget a product. Kept in the session, so no account is needed."""
    product = get_object_or_404(Product, slug=slug, is_active=True)
    saved = request.session.get(FAVORITES_KEY, [])
    active = product.pk not in saved
    if active:
        saved = [*saved, product.pk][-MAX_FAVORITES:]
    else:
        saved = [pk for pk in saved if pk != product.pk]
    request.session[FAVORITES_KEY] = saved
    if request.headers.get("Accept") == "application/json":
        return JsonResponse({"active": active, "count": len(saved)})
    url = request.POST.get("next", "")
    if url_has_allowed_host_and_scheme(url, allowed_hosts={request.get_host()}):
        return redirect(url)
    return redirect("catalog:favorites")


def product_list(request):
    form = ProductFilterForm(request.GET)
    form.is_valid()
    filters = form.cleaned_data
    category = filters.get("category")
    selected_brands = filters.get("brand") or []
    query = filters.get("q", "")
    sort = filters.get("sort") or selectors.DEFAULT_SORT
    products = selectors.list_products(
        category=category,
        brands=selected_brands,
        price_min=filters.get("price_min"),
        price_max=filters.get("price_max"),
        query=query,
        sort=sort,
    )
    page = Paginator(products, PAGE_SIZE).get_page(request.GET.get("page"))
    return render(
        request,
        "catalog/product_list.html",
        {
            "form": form,
            "errors": [message for messages in form.errors.values() for message in messages],
            "page": page,
            "page_numbers": page.paginator.get_elided_page_range(
                page.number, on_each_side=2, on_ends=1
            ),
            "category": category,
            "query": query,
            "sort": sort,
            "sorts": [(key, label) for key, (label, _) in selectors.SORTS.items()],
            "brands": selectors.brands_in(category),
            "selected_brands": {brand.slug for brand in selected_brands},
            "price_ranges": PRICE_RANGES,
        },
    )


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.select_related("category__parent", "brand"), slug=slug, is_active=True
    )
    variants = selectors.variants_for(product)
    if not variants:
        raise Http404("Sản phẩm chưa có phiên bản đang bán.")
    wanted = request.GET.get("v")
    variant = next((v for v in variants if v.sku == wanted), None)
    variant = variant or selectors.default_variant(product)
    own_review = review_form = None
    if request.user.is_authenticated and has_received(request.user, product):
        own_review = review_of(request.user, product)
        initial = {"rating": own_review.rating, "comment": own_review.comment} if own_review else {}
        review_form = ReviewForm(initial=initial)
    return render(
        request,
        "catalog/product_detail.html",
        {
            "product": product,
            "variants": variants,
            "variant": variant,
            "max_quantity": min(variant.available, MAX_QUANTITY),
            "specs": spec_rows(variants),
            "related": selectors.related_products(product),
            "reviews": product_reviews(product),
            "own_review": own_review,
            "review_form": review_form,
        },
    )
