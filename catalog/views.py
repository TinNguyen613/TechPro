"""Views for the catalog app (no business logic here)."""

from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, render

from cart.models import MAX_QUANTITY
from reviews.forms import ReviewForm
from reviews.selectors import has_received, product_reviews, review_of

from . import selectors
from .forms import ProductFilterForm
from .models import Product
from .specs import spec_rows

PAGE_SIZE = 12
HOME_DEALS = 4
BUILDER_POINTS = ["Kiểm tra tương thích", "Báo rõ lý do lỗi", "Thêm cả bộ vào giỏ"]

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
        {"deals": selectors.list_products()[:HOME_DEALS], "builder_points": BUILDER_POINTS},
    )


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
