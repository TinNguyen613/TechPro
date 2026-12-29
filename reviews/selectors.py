"""Read-only queries for the reviews app."""

from django.db.models import Count

from orders.models import Order, OrderItem

from .models import Review

MAX_SHOWN = 20


def product_reviews(product):
    """Visible reviews of a product with their average and number per rating."""
    visible = Review.objects.filter(product=product, is_visible=True)
    counts = dict(visible.order_by().values_list("rating").annotate(Count("pk")))
    total = sum(counts.values())
    average = sum(rating * count for rating, count in counts.items()) / total if total else 0
    # Round half up; round() would turn 4.5 into 4.
    full_stars = int(average + 0.5)
    return {
        "total": total,
        "average": average,
        "stars": "★" * full_stars + "☆" * (5 - full_stars),
        "bars": [
            {
                "rating": rating,
                "count": counts.get(rating, 0),
                "percent": counts.get(rating, 0) * 100 // total if total else 0,
            }
            for rating in range(5, 0, -1)
        ],
        "latest": visible.select_related("user")[:MAX_SHOWN],
    }


def review_of(user, product):
    return Review.objects.filter(user=user, product=product).first()


def has_received(user, product):
    """Whether one of the user's delivered orders contains the product."""
    return OrderItem.objects.filter(
        order__user=user, order__status=Order.Status.DELIVERED, variant__product=product
    ).exists()
