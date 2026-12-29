from pathlib import Path

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

STATIC_DIR = Path(__file__).parent / "static"
IMAGE_EXTENSIONS = ("webp", "jpg", "png")


def find_photo(folder, slug):
    """Static path of the photo named after the slug, or "" when there is none."""
    for extension in IMAGE_EXTENSIONS:
        path = f"catalog/{folder}/{slug}.{extension}"
        if (STATIC_DIR / path).is_file():
            return path
    return ""


class Category(models.Model):
    name = models.CharField("tên", max_length=100)
    slug = models.SlugField(unique=True)
    parent = models.ForeignKey(
        "self",
        verbose_name="danh mục cha",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="children",
    )

    class Meta:
        verbose_name = "danh mục"
        verbose_name_plural = "danh mục"
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def image(self):
        return find_photo("categories", self.slug)


class Brand(models.Model):
    name = models.CharField("tên", max_length=100, unique=True)
    slug = models.SlugField(unique=True)

    class Meta:
        verbose_name = "hãng"
        verbose_name_plural = "hãng"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Product(models.Model):
    category = models.ForeignKey(
        Category, verbose_name="danh mục", on_delete=models.PROTECT, related_name="products"
    )
    brand = models.ForeignKey(
        Brand, verbose_name="hãng", on_delete=models.PROTECT, related_name="products"
    )
    name = models.CharField("tên", max_length=200)
    slug = models.SlugField(max_length=220, unique=True)
    description = models.TextField("mô tả", blank=True)
    is_active = models.BooleanField("đang bán", default=True)
    created_at = models.DateTimeField("ngày tạo", auto_now_add=True)

    class Meta:
        verbose_name = "sản phẩm"
        verbose_name_plural = "sản phẩm"
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def image(self):
        return find_photo("products", self.slug)


class ProductVariant(models.Model):
    """The sellable unit: price, stock and technical specs live here."""

    product = models.ForeignKey(
        Product, verbose_name="sản phẩm", on_delete=models.PROTECT, related_name="variants"
    )
    name = models.CharField("tên phiên bản", max_length=100)
    sku = models.CharField("SKU", max_length=50, unique=True)
    list_price = models.BigIntegerField("giá niêm yết (đ)")
    sale_price = models.BigIntegerField("giá bán (đ)")
    on_hand = models.IntegerField("tồn kho", default=0)
    reserved = models.IntegerField("đang giữ", default=0)
    specs = models.JSONField("thông số", default=dict, blank=True)
    is_active = models.BooleanField("đang bán", default=True)

    class Meta:
        verbose_name = "phiên bản"
        verbose_name_plural = "phiên bản và tồn kho"
        ordering = ["product_id", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(sale_price__gt=0) & Q(sale_price__lte=F("list_price")),
                name="variant_sale_price_valid",
                violation_error_message="Giá bán phải lớn hơn 0 và không vượt giá niêm yết.",
            ),
            models.CheckConstraint(
                condition=Q(on_hand__gte=0),
                name="variant_on_hand_gte_0",
                violation_error_message="Tồn kho không được âm.",
            ),
            models.CheckConstraint(
                condition=Q(reserved__gte=0) & Q(reserved__lte=F("on_hand")),
                name="variant_reserved_valid",
                violation_error_message="Số đang giữ phải từ 0 đến bằng tồn kho.",
            ),
        ]

    def __str__(self):
        return f"{self.product.name} - {self.name}"

    def clean(self):
        # Constraint validation is skipped when a form leaves `reserved` out,
        # so check here to show a form error instead of an IntegrityError.
        if self.on_hand is not None and 0 <= self.on_hand < self.reserved:
            raise ValidationError(f"Tồn kho không được nhỏ hơn số đang giữ ({self.reserved}).")

    @property
    def available(self):
        return self.on_hand - self.reserved

    @property
    def discount_percent(self):
        return (self.list_price - self.sale_price) * 100 // self.list_price
