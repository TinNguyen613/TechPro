from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import F, Q

from pricing.models import money_field, percent_field

from .formatting import amount_in_words
from .images import data_url

tax_code_validator = RegexValidator(
    r"^(\d{10}(-\d{3})?|\d{12})$",
    "Mã số thuế gồm 10 số, 10 số kèm -001, hoặc 12 số.",
)


class BusinessInformation(models.Model):
    """The seller printed on invoices. Copied to an invoice when it is issued."""

    name = models.CharField("tên đơn vị bán hàng", max_length=200)
    tax_code = models.CharField("mã số thuế", max_length=14, validators=[tax_code_validator])
    address = models.CharField("địa chỉ", max_length=255)
    phone = models.CharField("số điện thoại", max_length=20)
    email = models.EmailField("email")
    representative = models.CharField("người đại diện", max_length=100)
    bank_account = models.CharField("tài khoản ngân hàng", max_length=150, blank=True)
    logo = models.BinaryField("logo", blank=True, default=bytes)

    class Meta:
        verbose_name = "thông tin đơn vị bán hàng"
        verbose_name_plural = "thông tin đơn vị bán hàng"
        constraints = [
            models.CheckConstraint(condition=Q(pk=1), name="business_information_single_row")
        ]

    def __str__(self):
        return self.name

    @property
    def logo_url(self):
        return data_url(self.logo)


class Invoice(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Bản nháp"
        PENDING = "pending", "Chờ phát hành"
        ISSUED = "issued", "Đã phát hành"
        CANCELLED = "cancelled", "Đã hủy"
        ADJUSTED = "adjusted", "Điều chỉnh"
        REPLACED = "replaced", "Thay thế"

    class Kind(models.TextChoices):
        ORIGINAL = "original", "Hóa đơn gốc"
        ADJUSTMENT = "adjustment", "Hóa đơn điều chỉnh"
        REPLACEMENT = "replacement", "Hóa đơn thay thế"

    class CustomerType(models.TextChoices):
        INDIVIDUAL = "individual", "Khách hàng cá nhân"
        BUSINESS = "business", "Khách hàng doanh nghiệp"

    class PaymentMethod(models.TextChoices):
        CASH = "cash", "Tiền mặt"
        TRANSFER = "transfer", "Chuyển khoản"
        EITHER = "either", "Tiền mặt/Chuyển khoản"

    code = models.CharField("mã hóa đơn", max_length=20, unique=True)
    order = models.ForeignKey(
        "orders.Order",
        verbose_name="đơn hàng",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="invoices",
    )
    kind = models.CharField("loại", max_length=12, choices=Kind.choices, default=Kind.ORIGINAL)
    original = models.ForeignKey(
        "self",
        verbose_name="hóa đơn gốc",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="follow_ups",
    )
    reason = models.CharField("lý do điều chỉnh/thay thế", max_length=255, blank=True)
    status = models.CharField(
        "trạng thái", max_length=10, choices=Status.choices, default=Status.DRAFT
    )

    customer_type = models.CharField(
        "loại khách hàng",
        max_length=10,
        choices=CustomerType.choices,
        default=CustomerType.INDIVIDUAL,
    )
    buyer_name = models.CharField("tên người mua", max_length=100, blank=True)
    company_name = models.CharField("tên công ty/đơn vị", max_length=200, blank=True)
    buyer_tax_code = models.CharField(
        "mã số thuế", max_length=14, blank=True, validators=[tax_code_validator]
    )
    buyer_address = models.CharField("địa chỉ", max_length=255)
    buyer_email = models.EmailField("email nhận hóa đơn", blank=True)
    buyer_phone = models.CharField("số điện thoại", max_length=20, blank=True)
    payment_method = models.CharField(
        "hình thức thanh toán",
        max_length=10,
        choices=PaymentMethod.choices,
        default=PaymentMethod.EITHER,
    )

    # Filled in when the invoice is issued, so later changes do not reach it.
    seller_name = models.CharField(max_length=200, blank=True)
    seller_tax_code = models.CharField(max_length=14, blank=True)
    seller_address = models.CharField(max_length=255, blank=True)
    seller_phone = models.CharField(max_length=20, blank=True)
    seller_email = models.EmailField(blank=True)
    seller_representative = models.CharField(max_length=100, blank=True)
    seller_bank_account = models.CharField(max_length=150, blank=True)

    # Given by a licensed e-invoice provider; empty for internal documents.
    symbol = models.CharField("ký hiệu", max_length=10, blank=True)
    number = models.CharField("số hóa đơn", max_length=8, blank=True)
    authority_code = models.CharField("mã của cơ quan thuế", max_length=50, blank=True)

    includes_vat = models.BooleanField("đơn giá nhập đã gồm VAT", default=True)
    input_discount = money_field("chiết khấu nhập (đ)", default=0)
    goods_total = money_field("tổng tiền hàng (đ)", default=0)
    discount = money_field("chiết khấu (đ)", default=0)
    taxable_total = money_field("giá tính thuế (đ)", default=0)
    vat_total = money_field("tiền thuế VAT (đ)", default=0)
    grand_total = money_field("tổng thanh toán (đ)", default=0)

    requested_by_customer = models.BooleanField("khách yêu cầu", default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="người lập",
        null=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    created_at = models.DateTimeField("ngày tạo", auto_now_add=True)
    issued_at = models.DateTimeField("ngày phát hành", null=True, blank=True)

    class Meta:
        verbose_name = "hóa đơn GTGT"
        verbose_name_plural = "hóa đơn GTGT"
        ordering = ["-created_at", "-id"]
        permissions = [("issue_invoice", "Được phát hành, điều chỉnh, thay thế hóa đơn")]
        constraints = [
            models.UniqueConstraint(
                fields=["order"],
                condition=Q(kind="original") & ~Q(status="cancelled"),
                name="invoice_one_original_per_order",
            ),
            models.UniqueConstraint(
                fields=["original"],
                condition=Q(status__in=["draft", "pending"]),
                name="invoice_one_open_follow_up",
            ),
            models.CheckConstraint(
                condition=Q(kind="original", original__isnull=True)
                | (~Q(kind="original") & Q(original__isnull=False)),
                name="invoice_follow_up_has_original",
            ),
            models.CheckConstraint(
                condition=Q(taxable_total=F("goods_total") - F("discount"))
                & Q(grand_total=F("taxable_total") + F("vat_total")),
                name="invoice_totals_match",
            ),
            models.CheckConstraint(
                condition=Q(kind="adjustment")
                | Q(taxable_total__gte=0, vat_total__gte=0, discount__gte=0),
                name="invoice_only_adjustments_go_negative",
            ),
        ]

    def __str__(self):
        return self.code

    @property
    def buyer(self):
        return self.company_name or self.buyer_name

    @property
    def is_editable(self):
        return self.status == self.Status.DRAFT

    @property
    def is_final(self):
        """Issued at some point: its content can never change again."""
        return self.issued_at is not None

    @property
    def can_be_corrected(self):
        return self.status in (self.Status.ISSUED, self.Status.ADJUSTED)

    @property
    def is_legal(self):
        """Only a licensed provider can turn this into a legal e-invoice."""
        return bool(self.number and self.symbol)

    @property
    def total_in_words(self):
        return amount_in_words(self.grand_total)


class InvoiceItem(models.Model):
    """Snapshot of one line. Cost and markup are internal and never printed."""

    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="items")
    variant = models.ForeignKey(
        "catalog.ProductVariant",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="invoice_items",
    )
    description = models.CharField("tên hàng hóa, dịch vụ", max_length=255)
    unit = models.CharField("đơn vị tính", max_length=20, default="Cái")
    quantity = models.IntegerField("số lượng")
    input_price = models.DecimalField("đơn giá nhập (đ)", max_digits=17, decimal_places=2)
    unit_price = models.DecimalField("đơn giá chưa thuế (đ)", max_digits=19, decimal_places=4)
    amount = money_field("thành tiền (đ)")
    discount = money_field("chiết khấu (đ)", default=0)
    taxable = money_field("giá tính thuế (đ)")
    vat_rate = percent_field("thuế suất (%)", null=True, blank=True)
    vat = money_field("tiền thuế (đ)")
    total = money_field("cộng (đ)")
    cost_price = money_field("giá vốn (đ)", null=True, blank=True)
    markup_percent = percent_field("tỷ lệ tăng (%)", 500, null=True, blank=True)

    class Meta:
        verbose_name = "dòng hóa đơn"
        verbose_name_plural = "dòng hóa đơn"
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(condition=~Q(quantity=0), name="invoice_item_quantity_not_0"),
            models.CheckConstraint(
                condition=Q(taxable=F("amount") - F("discount"))
                & Q(total=F("taxable") + F("vat")),
                name="invoice_item_totals_match",
            ),
            models.CheckConstraint(
                condition=Q(vat_rate__isnull=True) | Q(vat_rate__gte=0, vat_rate__lte=100),
                name="invoice_item_vat_valid",
            ),
        ]

    def __str__(self):
        return f"{self.description} x {self.quantity}"


class InvoiceSignature(models.Model):
    """A name and drawing that confirm the document internally.

    This is not a digital signature under the law on electronic transactions.
    """

    class Role(models.TextChoices):
        BUYER = "buyer", "Người mua hàng"
        SELLER = "seller", "Người bán hàng"

    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="signatures")
    role = models.CharField("vai trò", max_length=6, choices=Role.choices)
    signer_name = models.CharField("tên người ký", max_length=100, blank=True)
    image = models.BinaryField("hình chữ ký", blank=True, default=bytes)
    signed_at = models.DateTimeField("lúc ký", auto_now=True)

    class Meta:
        verbose_name = "chữ ký xác nhận"
        verbose_name_plural = "chữ ký xác nhận"
        constraints = [
            models.UniqueConstraint(fields=["invoice", "role"], name="invoice_signature_role_uniq")
        ]

    def __str__(self):
        return f"{self.get_role_display()}: {self.signer_name}"

    @property
    def image_url(self):
        return data_url(self.image)


class InvoiceHistory(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="history")
    action = models.CharField("thao tác", max_length=100)
    note = models.CharField("ghi chú", max_length=255, blank=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="người thực hiện",
        null=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    created_at = models.DateTimeField("thời điểm", auto_now_add=True)

    class Meta:
        verbose_name = "lịch sử hóa đơn"
        verbose_name_plural = "lịch sử hóa đơn"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return self.action
