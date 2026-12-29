"""Read-only queries for the catalog app."""

import re
import unicodedata

from django.db.models import Avg, Case, Count, Exists, F, OuterRef, Q, Subquery, Value, When
from django.db.models.functions import Collate, Concat

from reviews.models import Review

from .models import Brand, Category, Product, ProductVariant

DEFAULT_SORT = "deal"
SORTS = {
    "deal": ("Ưu đãi nhiều nhất", ["-discount_percent", "pk"]),
    "price_asc": ("Giá thấp đến cao", ["sale_price", "pk"]),
    "price_desc": ("Giá cao đến thấp", ["-sale_price", "pk"]),
    "newest": ("Mới nhất", ["-created_at", "-pk"]),
    # The database sorts by character code, which puts "Zalman" before "Áo".
    "name": ("Tên A-Z", [Collate("name", "vi-x-icu"), "pk"]),
}


def root_categories():
    return Category.objects.filter(parent=None).order_by("pk").prefetch_related("children")


def brands_in(category=None):
    """Brands that have something on sale, optionally within one category."""
    products = Product.objects.filter(is_active=True, variants__is_active=True)
    if category:
        products = products.filter(_in_category(category))
    return Brand.objects.filter(pk__in=products.values("brand"))


def list_products(
    *, category=None, brands=(), price_min=None, price_max=None, query="", sort=DEFAULT_SORT
):
    """Products on sale, each annotated with the variant shown on its card.

    That variant is the cheapest one in stock within the price range, so the
    price displayed always agrees with the price filter and the sort order.
    """
    offers = _best_first(ProductVariant.objects.filter(product=OuterRef("pk"), is_active=True))
    if price_min is not None:
        offers = offers.filter(sale_price__gte=price_min)
    if price_max is not None:
        offers = offers.filter(sale_price__lte=price_max)

    active_variants = (
        ProductVariant.objects.filter(product=OuterRef("pk"), is_active=True)
        .order_by()
        .values("product")
        .annotate(total=Count("pk"))
        .values("total")
    )
    reviews = (
        Review.objects.filter(product=OuterRef("pk"), is_visible=True)
        .order_by()
        .values("product")
        .annotate(total=Count("pk"), average=Avg("rating"))
    )
    # Join each product to its one offer. Fetching every field of the offer with its
    # own subquery made the database look for the same variant many times per product.
    products = (
        Product.objects.filter(is_active=True, variants=Subquery(offers.values("pk")[:1]))
        .select_related("category", "brand")
        .annotate(
            sku=F("variants__sku"),
            sale_price=F("variants__sale_price"),
            list_price=F("variants__list_price"),
            stock=F("variants__on_hand") - F("variants__reserved"),
            variant_count=Subquery(active_variants),
            review_count=Subquery(reviews.values("total")),
            review_average=Subquery(reviews.values("average")),
        )
        .annotate(
            discount_percent=(F("list_price") - F("sale_price")) * 100 / F("list_price"),
        )
    )
    if category:
        products = products.filter(_in_category(category))
    if brands:
        products = products.filter(brand__in=brands)
    if query:
        products = _search(products, query)
    return products.order_by(*SORTS[sort][1])


def related_products(product, limit=4):
    """Others from the same category, then from its neighbours under the same parent."""
    related = list(list_products(category=product.category).exclude(pk=product.pk)[:limit])
    if len(related) < limit and product.category.parent:
        others = list_products(category=product.category.parent).exclude(
            category=product.category
        )
        related += others[: limit - len(related)]
    return related


def variants_for(product):
    """Variants on sale, in a stable display order."""
    return list(product.variants.filter(is_active=True).order_by("pk"))


def default_variant(product):
    return _best_first(product.variants.filter(is_active=True)).first()


def _best_first(variants):
    sold_out = Case(When(on_hand__gt=F("reserved"), then=0), default=1)
    return variants.order_by(sold_out, "sale_price", "pk")


def _in_category(category):
    return Q(category=category) | Q(category__parent=category)


def _search(products, query):
    """Accent-insensitive search: every word must start a word of the product.

    Matching word starts keeps "may in" from finding "máy tính", which merely
    contains the letters "in".
    """
    words = re.findall(r"\w+", unicodedata.normalize("NFC", query))
    if not words:
        return products.none()
    products = products.annotate(
        search_text=Concat("name", Value(" "), "brand__name", Value(" "), "category__name")
    )
    for word in words:
        pattern = rf"\m{word}"
        in_variant = ProductVariant.objects.filter(product=OuterRef("pk"), is_active=True).filter(
            Q(name__unaccent__iregex=pattern) | Q(sku__iregex=pattern)
        )
        products = products.filter(
            Q(search_text__unaccent__iregex=pattern) | Q(Exists(in_variant))
        )
    return products
