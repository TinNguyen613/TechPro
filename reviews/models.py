from django.conf import settings
from django.db import models
from django.db.models import Q


class Review(models.Model):
    class Rating(models.IntegerChoices):
        EXCELLENT = 5, "5 sao - Rất tốt"
        GOOD = 4, "4 sao - Tốt"
        AVERAGE = 3, "3 sao - Bình thường"
        POOR = 2, "2 sao - Kém"
        BAD = 1, "1 sao - Rất kém"

    product = models.ForeignKey(
        "catalog.Product", verbose_name="sản phẩm", on_delete=models.PROTECT, related_name="reviews"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="khách hàng",
        on_delete=models.PROTECT,
        related_name="reviews",
    )
    rating = models.PositiveSmallIntegerField("số sao", choices=Rating.choices)
    comment = models.TextField("nhận xét", max_length=1000, blank=True)
    is_visible = models.BooleanField("đang hiện", default=True)
    created_at = models.DateTimeField("ngày đánh giá", auto_now_add=True)

    class Meta:
        verbose_name = "đánh giá"
        verbose_name_plural = "đánh giá"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["product", "user"], name="review_product_user_uniq"),
            models.CheckConstraint(
                condition=Q(rating__gte=1) & Q(rating__lte=5), name="review_rating_1_5"
            ),
        ]

    def __str__(self):
        return f"{self.product}: {self.rating} sao"

    @property
    def stars(self):
        return "★" * self.rating + "☆" * (5 - self.rating)
