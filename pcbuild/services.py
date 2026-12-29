"""All writes for the pcbuild app."""

from django.db import transaction

from cart.services import CartError, add_item

from .selectors import get_build


class BuildError(Exception):
    """The build cannot be added to the cart; the message is shown to the visitor."""


@transaction.atomic
def add_build_to_cart(*, cart_id, skus):
    """Add one of each part, or nothing at all, and return the cart."""
    build = get_build(skus)
    if not build.is_complete:
        raise BuildError("Hãy chọn đủ các linh kiện trước khi thêm vào giỏ.")
    if build.error_count:
        raise BuildError("Cấu hình còn lỗi tương thích nên chưa thể thêm vào giỏ.")
    cart = None
    for variant in build.parts:
        try:
            cart = add_item(cart_id=cart.pk if cart else cart_id, sku=variant.sku, quantity=1)
        except CartError as error:
            raise BuildError(f"{variant}: {error}") from error
    return cart
