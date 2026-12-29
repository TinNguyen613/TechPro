"""All writes for the reviews app."""

from django.db import transaction

from .models import Review
from .selectors import has_received


class ReviewError(Exception):
    """The review is refused; the message is shown to the customer."""


@transaction.atomic
def submit_review(*, user, product, rating, comment):
    """Add the customer's review, or replace the one they already wrote."""
    if not has_received(user, product):
        raise ReviewError("Chỉ khách đã nhận sản phẩm này mới được đánh giá.")
    review, _ = Review.objects.update_or_create(
        user=user, product=product, defaults={"rating": rating, "comment": comment}
    )
    return review


def upsert_demo_review(*, user, product, rating, comment):
    """Store a made-up review for the demo, without checking for a purchase."""
    Review.objects.update_or_create(
        user=user, product=product, defaults={"rating": rating, "comment": comment}
    )
