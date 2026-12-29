from django.conf import settings
from django.db import models
from django.db.models import F, Q


class Region(models.TextChoices):
    NORTH = "north", "Miền Bắc"
    CENTRAL = "central", "Miền Trung"
    SOUTH = "south", "Miền Nam"


class DiscountCode(models.Model):
    class Kind(models.TextChoices):
        PERCENT = "percent", "Phần trăm"
        FIXED = "fixed", "Số tiền cố định"

    code = models.CharField("mã", max_length=30, unique=True)
    kind = models.CharField("loại", max_length=10, choices=Kind.choices)
    value = models.BigIntegerField("giá trị", help_text="Phần trăm (1-100) hoặc số tiền (đ).")
    max_discount = models.BigIntegerField("giảm tối đa (đ)", null=True, blank=True)
    min_subtotal = models.BigIntegerField("đơn tối thiểu (đ)", default=0)
    is_active = models.BooleanField("đang áp dụng", default=True)

    class Meta:
        verbose_name = "mã giảm giá"
        verbose_name_plural = "mã giảm giá"
        ordering = ["code"]
        constraints = [
            models.CheckConstraint(
                condition=Q(value__gt=0) & (Q(kind="fixed") | Q(value__lte=100)),
                name="discount_value_valid",
                violation_error_message="Giá trị phải lớn hơn 0; loại phần trăm không quá 100.",
            ),
            models.CheckConstraint(
                condition=Q(min_subtotal__gte=0)
                & (Q(max_discount__isnull=True) | Q(max_discount__gt=0)),
                name="discount_limits_valid",
                violation_error_message="Đơn tối thiểu không âm; mức giảm tối đa phải lớn hơn 0.",
            ),
        ]

    def __str__(self):
        return self.code


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Chờ xác nhận"
        CONFIRMED = "confirmed", "Đã xác nhận"
        SHIPPING = "shipping", "Đang giao"
        DELIVERED = "delivered", "Đã giao"
        CANCELLED = "cancelled", "Đã hủy"

    class PaymentMethod(models.TextChoices):
        COD = "cod", "Thanh toán khi nhận hàng (COD)"
        BANK = "bank", "Chuyển khoản ngân hàng (giả lập)"
        VNPAY = "vnpay", "VNPay giả lập"

    class PaymentStatus(models.TextChoices):
        UNPAID = "unpaid", "Chưa thanh toán"
        PAID = "paid", "Đã thanh toán"
        FAILED = "failed", "Thanh toán thất bại"

    code = models.CharField("mã đơn", max_length=20, unique=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="tài khoản",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="orders",
        help_text="Để trống khi khách mua không cần tài khoản.",
    )
    idempotency_key = models.CharField(max_length=64, editable=False)
    full_name = models.CharField("họ tên", max_length=100)
    phone = models.CharField("số điện thoại", max_length=15)
    email = models.EmailField("email")
    address = models.CharField("địa chỉ", max_length=255)
    region = models.CharField(
        "khu vực", max_length=10, choices=Region.choices, default=Region.CENTRAL
    )
    status = models.CharField(
        "trạng thái", max_length=10, choices=Status.choices, default=Status.PENDING
    )
    payment_method = models.CharField(
        "phương thức thanh toán", max_length=10, choices=PaymentMethod.choices
    )
    payment_status = models.CharField(
        "tình trạng thanh toán",
        max_length=10,
        choices=PaymentStatus.choices,
        default=PaymentStatus.UNPAID,
    )
    discount_code = models.ForeignKey(
        DiscountCode,
        verbose_name="mã giảm giá",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="orders",
    )
    subtotal = models.BigIntegerField("tạm tính (đ)")
    discount = models.BigIntegerField("giảm giá (đ)", default=0)
    shipping_fee = models.BigIntegerField("phí vận chuyển (đ)", default=0)
    total = models.BigIntegerField("tổng cộng (đ)")
    created_at = models.DateTimeField("ngày đặt", auto_now_add=True)

    class Meta:
        verbose_name = "đơn hàng"
        verbose_name_plural = "đơn hàng"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["email", "idempotency_key"], name="order_email_idempotency_key_uniq"
            ),
            models.CheckConstraint(
                condition=Q(subtotal__gte=0)
                & Q(discount__gte=0)
                & Q(discount__lte=F("subtotal"))
                & Q(shipping_fee__gte=0),
                name="order_amounts_valid",
            ),
            models.CheckConstraint(
                condition=Q(total=F("subtotal") - F("discount") + F("shipping_fee")),
                name="order_total_matches",
            ),
        ]

    def __str__(self):
        return self.code

    @property
    def awaiting_payment(self):
        """Everything but cash on delivery is paid before the order is confirmed."""
        return (
            self.payment_method != self.PaymentMethod.COD
            and self.payment_status != self.PaymentStatus.PAID
            and self.status != self.Status.CANCELLED
        )


class OrderItem(models.Model):
    """Snapshot of what was bought; later catalog edits must not change it."""

    order = models.ForeignKey(
        Order, verbose_name="đơn hàng", on_delete=models.PROTECT, related_name="items"
    )
    variant = models.ForeignKey(
        "catalog.ProductVariant",
        verbose_name="phiên bản",
        on_delete=models.PROTECT,
        related_name="order_items",
    )
    product_name = models.CharField("sản phẩm", max_length=200)
    variant_name = models.CharField("tên phiên bản", max_length=100)
    sku = models.CharField("SKU", max_length=50)
    unit_price = models.BigIntegerField("đơn giá (đ)")
    quantity = models.IntegerField("số lượng")
    line_total = models.BigIntegerField("thành tiền (đ)")
    # Internal, from the price table at the time of sale. Never shown to customers.
    cost_price = models.DecimalField(
        "giá vốn (đ)", max_digits=15, decimal_places=0, null=True, blank=True, editable=False
    )
    markup_percent = models.DecimalField(
        "tỷ lệ tăng (%)", max_digits=5, decimal_places=2, null=True, blank=True, editable=False
    )

    class Meta:
        verbose_name = "dòng đơn hàng"
        verbose_name_plural = "dòng đơn hàng"
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gte=1) & Q(quantity__lte=99), name="order_item_quantity_1_99"
            ),
            models.CheckConstraint(condition=Q(unit_price__gt=0), name="order_item_price_gt_0"),
            models.CheckConstraint(
                condition=Q(line_total=F("unit_price") * F("quantity")),
                name="order_item_line_total_matches",
            ),
        ]

    def __str__(self):
        return f"{self.product_name} x {self.quantity}"


class OrderStatusEvent(models.Model):
    """One row per status change; gives the timeline shown to the customer."""

    order = models.ForeignKey(
        Order, verbose_name="đơn hàng", on_delete=models.PROTECT, related_name="events"
    )
    status = models.CharField("trạng thái", max_length=10, choices=Order.Status.choices)
    created_at = models.DateTimeField("thời điểm", auto_now_add=True)

    class Meta:
        verbose_name = "mốc trạng thái"
        verbose_name_plural = "mốc trạng thái"
        ordering = ["created_at", "id"]

    def __str__(self):
        return self.get_status_display()
