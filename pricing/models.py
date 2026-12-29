"""Internal cost data. Kept out of the catalog so shop pages can never show it."""

from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q

from .markup import default_markup, selling_price

MAX_COST = Decimal(10**10)
MAX_MARKUP = Decimal(500)


def money_field(label, **options):
    """Whole VND stored as an exact decimal."""
    return models.DecimalField(label, max_digits=15, decimal_places=0, **options)


def percent_field(label, highest=100, **options):
    return models.DecimalField(
        label,
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(highest)],
        **options,
    )


class PricingConfiguration(models.Model):
    """The one row of shop-wide defaults."""

    low_limit = money_field("mốc thứ nhất (đ)", default=1_000_000)
    high_limit = money_field("mốc thứ hai (đ)", default=5_000_000)
    low_markup = percent_field("tỷ lệ tăng dưới mốc thứ nhất (%)", MAX_MARKUP, default=20)
    middle_markup = percent_field("tỷ lệ tăng giữa hai mốc (%)", MAX_MARKUP, default=22)
    high_markup = percent_field("tỷ lệ tăng trên mốc thứ hai (%)", MAX_MARKUP, default=25)
    shipping_vat_rate = percent_field(
        "thuế suất VAT của phí vận chuyển (%)",
        null=True,
        blank=True,
        help_text="Để trống thì nhập khi lập từng hóa đơn.",
    )

    class Meta:
        verbose_name = "cấu hình tỷ lệ tăng giá"
        verbose_name_plural = "cấu hình tỷ lệ tăng giá"
        constraints = [
            models.CheckConstraint(condition=Q(pk=1), name="pricing_configuration_single_row"),
            models.CheckConstraint(
                condition=Q(low_limit__gt=0) & Q(low_limit__lt=F("high_limit")),
                name="pricing_limits_ordered",
                violation_error_message="Mốc thứ nhất phải lớn hơn 0 và nhỏ hơn mốc thứ hai.",
            ),
        ]

    def __str__(self):
        return "Tỷ lệ tăng giá mặc định"


class VariantCost(models.Model):
    """One row of the price table: what a variant costs us and how it is marked up."""

    variant = models.OneToOneField(
        "catalog.ProductVariant",
        verbose_name="phiên bản",
        on_delete=models.PROTECT,
        related_name="cost",
    )
    cost_price = money_field("giá vốn (đ)")
    markup_percent = percent_field(
        "tỷ lệ tăng (%)",
        MAX_MARKUP,
        null=True,
        blank=True,
        help_text="Để trống thì theo mức mặc định của giá vốn.",
    )
    vat_rate = percent_field("thuế suất VAT (%)", null=True, blank=True)
    quantity = models.PositiveIntegerField("số lượng dự kiến", default=1)
    is_active = models.BooleanField("còn trong bảng giá", default=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="người sửa",
        null=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    updated_at = models.DateTimeField("lúc sửa", auto_now=True)

    class Meta:
        verbose_name = "giá vốn sản phẩm"
        verbose_name_plural = "bảng giá vốn"
        ordering = ["variant__product__category_id", "variant__product__name", "variant_id"]
        constraints = [
            models.CheckConstraint(condition=Q(cost_price__gt=0), name="variant_cost_gt_0"),
            models.CheckConstraint(
                condition=Q(markup_percent__isnull=True) | Q(markup_percent__gte=0),
                name="variant_cost_markup_gte_0",
            ),
            models.CheckConstraint(
                condition=Q(vat_rate__isnull=True) | Q(vat_rate__gte=0, vat_rate__lte=100),
                name="variant_cost_vat_valid",
            ),
        ]

    def __str__(self):
        return str(self.variant)

    def clean(self):
        if self.cost_price is not None and not 0 < self.cost_price <= MAX_COST:
            raise ValidationError({"cost_price": "Giá vốn phải lớn hơn 0 và không quá 10 tỷ."})

    def effective_markup(self, configuration):
        if self.markup_percent is not None:
            return self.markup_percent
        return default_markup(self.cost_price, configuration)

    def planned_price(self, configuration):
        """Selling price before VAT."""
        return selling_price(self.cost_price, self.effective_markup(configuration))
