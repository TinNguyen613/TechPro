from django.db import models
from django.db.models import Q

from orders.models import Region

MAX_QUANTITY = 99


class Cart(models.Model):
    """A visitor's cart; its id is kept in the session."""

    region = models.CharField(
        "khu vực giao hàng", max_length=10, choices=Region.choices, default=Region.CENTRAL
    )
    discount_code = models.ForeignKey(
        "orders.DiscountCode",
        verbose_name="mã giảm giá",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    created_at = models.DateTimeField("ngày tạo", auto_now_add=True)

    class Meta:
        verbose_name = "giỏ hàng"
        verbose_name_plural = "giỏ hàng"


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey(
        "catalog.ProductVariant", on_delete=models.PROTECT, related_name="cart_items"
    )
    quantity = models.IntegerField("số lượng")

    class Meta:
        verbose_name = "dòng giỏ hàng"
        verbose_name_plural = "dòng giỏ hàng"
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["cart", "variant"], name="cart_item_variant_uniq"),
            models.CheckConstraint(
                condition=Q(quantity__gte=1) & Q(quantity__lte=MAX_QUANTITY),
                name="cart_item_quantity_1_99",
            ),
        ]
