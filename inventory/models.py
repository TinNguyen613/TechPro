from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

MAX_QUANTITY = 100_000
MAX_UNIT_COST = 10**10


class Supplier(models.Model):
    name = models.CharField("tên", max_length=150, unique=True)
    phone = models.CharField("số điện thoại", max_length=15, blank=True)

    class Meta:
        verbose_name = "nhà cung cấp"
        verbose_name_plural = "nhà cung cấp"
        ordering = ["name"]

    def __str__(self):
        return self.name


class StockReceipt(models.Model):
    """Goods received from a supplier. Saving one adds its items to stock, once."""

    supplier = models.ForeignKey(
        Supplier, verbose_name="nhà cung cấp", on_delete=models.PROTECT, related_name="receipts"
    )
    received_on = models.DateField("ngày nhập", default=timezone.localdate)
    note = models.CharField("ghi chú", max_length=255, blank=True)
    total = models.BigIntegerField("tổng cộng (đ)", editable=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="người lập",
        on_delete=models.PROTECT,
        related_name="+",
        editable=False,
    )
    created_at = models.DateTimeField("lúc lập", auto_now_add=True)

    class Meta:
        verbose_name = "phiếu nhập kho"
        verbose_name_plural = "phiếu nhập kho"
        ordering = ["-id"]
        constraints = [
            models.CheckConstraint(condition=Q(total__gt=0), name="receipt_total_gt_0"),
        ]

    def __str__(self):
        return self.code

    def clean(self):
        if self.received_on and self.received_on > timezone.localdate():
            raise ValidationError({"received_on": "Ngày nhập không được ở tương lai."})

    @property
    def code(self):
        return f"PN{self.pk:05d}" if self.pk else "Phiếu mới"


class StockReceiptItem(models.Model):
    receipt = models.ForeignKey(StockReceipt, on_delete=models.PROTECT, related_name="items")
    variant = models.ForeignKey(
        "catalog.ProductVariant",
        verbose_name="sản phẩm",
        on_delete=models.PROTECT,
        related_name="receipt_items",
    )
    quantity = models.IntegerField(
        "số lượng", validators=[MinValueValidator(1), MaxValueValidator(MAX_QUANTITY)]
    )
    unit_cost = models.BigIntegerField(
        "đơn giá nhập (đ)", validators=[MinValueValidator(1), MaxValueValidator(MAX_UNIT_COST)]
    )
    line_total = models.BigIntegerField("thành tiền (đ)", editable=False)

    class Meta:
        verbose_name = "dòng nhập kho"
        verbose_name_plural = "sản phẩm nhập"
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["receipt", "variant"], name="receipt_item_variant_uniq"
            ),
            models.CheckConstraint(
                condition=Q(quantity__gte=1) & Q(quantity__lte=MAX_QUANTITY),
                name="receipt_item_quantity_valid",
            ),
            models.CheckConstraint(
                condition=Q(unit_cost__gt=0), name="receipt_item_unit_cost_gt_0"
            ),
            models.CheckConstraint(
                condition=Q(line_total=F("unit_cost") * F("quantity")),
                name="receipt_item_line_total_matches",
            ),
        ]

    def __str__(self):
        return f"{self.variant} x {self.quantity}"
