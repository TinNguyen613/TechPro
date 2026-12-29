"""All writes for the invoices app.

Life of an invoice: draft -> pending -> issued. Only a draft can be edited.
An issued invoice never changes; it is corrected by a new invoice, and is then
marked as adjusted or replaced.
"""

import secrets
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone

from orders.models import Order
from orders.services import CODE_ALPHABET
from pricing.selectors import cost_snapshot

from .calculation import CalculationError, calculate
from .models import (
    BusinessInformation,
    Invoice,
    InvoiceHistory,
    InvoiceItem,
    InvoiceSignature,
)
from .providers import ProviderError, get_provider
from .selectors import buyer_from_order, get_business, lines_from_order, lines_of

MAX_LINE_TOTAL = 10**12

Status, Kind = Invoice.Status, Invoice.Kind

BUYER_FIELDS = [
    "customer_type", "buyer_name", "company_name", "buyer_tax_code", "buyer_address",
    "buyer_email", "buyer_phone", "payment_method",
]
SELLER_FIELDS = [
    "name", "tax_code", "address", "phone", "email", "representative", "bank_account",
]


class InvoiceError(Exception):
    """The action is refused; the message is shown to the user."""


def build(invoice, data, lines):
    """Fill `invoice` from the form and return its items. Nothing is saved."""
    if not lines:
        raise InvoiceError("Hóa đơn cần ít nhất một dòng hàng hóa, dịch vụ.")
    if invoice.kind != Kind.ADJUSTMENT and any(line["quantity"] < 1 for line in lines):
        raise InvoiceError("Số lượng phải từ 1 trở lên. Chỉ hóa đơn điều chỉnh được ghi số âm.")
    for name in [*BUYER_FIELDS, "includes_vat"]:
        setattr(invoice, name, data.get(name, getattr(invoice, name)))
    invoice.input_discount = data.get("input_discount") or Decimal(0)
    try:
        amounts, totals = calculate(
            [(line["quantity"], Decimal(line["input_price"]), line["vat_rate"]) for line in lines],
            discount=invoice.input_discount,
            includes_vat=invoice.includes_vat,
        )
    except CalculationError as error:
        raise InvoiceError(str(error)) from None
    if any(abs(line_amounts.total) >= MAX_LINE_TOTAL for line_amounts in amounts):
        raise InvoiceError("Thành tiền của một dòng quá lớn.")
    for name, value in vars(totals).items():
        setattr(invoice, name, value)
    return [
        InvoiceItem(**line, **vars(line_amounts)) for line, line_amounts in zip(lines, amounts)
    ]


def save_draft(*, data, lines, user, code=None, order=None, signatures=None, requested=False):
    """Create a draft, or save the draft `code`. Returns the invoice."""
    try:
        with transaction.atomic():
            if code:
                invoice = _lock(code)
                if not invoice.is_editable:
                    raise InvoiceError("Chỉ sửa được bản nháp.")
            else:
                if order and order.status == Order.Status.CANCELLED:
                    raise InvoiceError("Đơn đã hủy nên không lập hóa đơn.")
                invoice = Invoice(
                    code=_new_code(), order=order, created_by=user, requested_by_customer=requested
                )
            items = build(invoice, data, lines)
            _stamp_costs(invoice, items)
            is_new = invoice.pk is None
            invoice.save()
            # Lines of a draft are not records yet, so they are simply rewritten.
            invoice.items.all().delete()
            for item in items:
                item.invoice = invoice
            InvoiceItem.objects.bulk_create(items)
            for role, signature in (signatures or {}).items():
                _save_signature(invoice, role, **signature)
            _log(invoice, "Tạo bản nháp" if is_new else "Sửa bản nháp", user,
                 "Khách hàng yêu cầu" if requested else "")
            return invoice
    except IntegrityError as error:
        if "invoice_one_original_per_order" in str(error):
            raise InvoiceError("Đơn hàng này đã có hóa đơn.") from None
        raise


def request_invoice(*, order, data, user):
    """A customer asks for an invoice: staff get a draft with the order's lines."""
    return save_draft(
        data={**buyer_from_order(order), **data},
        lines=lines_from_order(order),
        user=user,
        order=order,
        requested=True,
    )


@transaction.atomic
def submit(*, code, user):
    invoice = _lock(code)
    _require(invoice, [Status.DRAFT], "Chỉ gửi được bản nháp.")
    _check_complete(invoice)
    return _move(invoice, Status.PENDING, "Gửi chờ phát hành", user)


@transaction.atomic
def return_to_draft(*, code, user):
    invoice = _lock(code)
    _require(invoice, [Status.PENDING], "Hóa đơn không ở trạng thái chờ phát hành.")
    return _move(invoice, Status.DRAFT, "Trả về bản nháp", user)


@transaction.atomic
def cancel(*, code, user, reason):
    """Drop an invoice that was never issued. Issued ones are corrected instead."""
    invoice = _lock(code)
    _require(
        invoice, [Status.DRAFT, Status.PENDING],
        "Hóa đơn đã phát hành không hủy trực tiếp được, hãy lập hóa đơn điều chỉnh hoặc thay thế.",
    )
    return _move(invoice, Status.CANCELLED, "Hủy hóa đơn", user, _required_reason(reason))


@transaction.atomic
def issue(*, code, user):
    """Freeze the invoice and hand it to the configured e-invoice provider."""
    invoice = _lock(code)
    _require(invoice, [Status.DRAFT, Status.PENDING], "Hóa đơn này đã được xử lý.")
    items = _check_complete(invoice)
    business = get_business()
    if business is None:
        raise InvoiceError("Hãy nhập Thông tin đơn vị bán hàng trước khi phát hành.")

    original = None
    if invoice.original_id:
        original = Invoice.objects.select_for_update().get(pk=invoice.original_id)
        if not original.can_be_corrected:
            raise InvoiceError(f"Hóa đơn gốc {original.code} không còn hiệu lực để xử lý tiếp.")

    copy_seller(invoice, business)
    try:
        result = get_provider().issue(invoice, items)
    except ProviderError as error:
        raise InvoiceError(f"Nhà cung cấp hóa đơn từ chối: {error}") from None
    invoice.symbol, invoice.number = result.symbol, result.number
    invoice.authority_code = result.authority_code
    invoice.issued_at = timezone.now()
    invoice.status = Status.ISSUED
    invoice.save()
    _log(invoice, "Phát hành", user, "" if invoice.is_legal else "Chứng từ nội bộ")

    if original:
        adjusted = invoice.kind == Kind.ADJUSTMENT
        _move(
            original, Status.ADJUSTED if adjusted else Status.REPLACED,
            "Được điều chỉnh" if adjusted else "Được thay thế", user, f"Bởi {invoice.code}",
        )
    return invoice


def start_correction(*, code, kind, reason, user):
    """Open the draft that will adjust or replace an issued invoice.

    A replacement starts as a full copy. An adjustment starts without lines:
    staff enter only the differences (a negative quantity means less).
    """
    reason = _required_reason(reason)
    try:
        with transaction.atomic():
            original = _lock(code)
            if not original.can_be_corrected:
                raise InvoiceError("Chỉ xử lý được hóa đơn đã phát hành.")
            draft = Invoice(
                code=_new_code(), order=original.order, kind=kind, original=original,
                reason=reason, created_by=user,
            )
            for name in [*BUYER_FIELDS, "includes_vat"]:
                setattr(draft, name, getattr(original, name))
            items = []
            if kind == Kind.REPLACEMENT:
                items = build(
                    draft, {"input_discount": original.input_discount}, lines_of(original)
                )
                _stamp_costs(draft, items, original)
            draft.save()
            for item in items:
                item.invoice = draft
            InvoiceItem.objects.bulk_create(items)
            _log(draft, f"Lập {Kind(kind).label.lower()}", user, f"Cho {original.code}: {reason}")
            _log(original, f"Lập {Kind(kind).label.lower()}", user, f"{draft.code}: {reason}")
            return draft
    except IntegrityError as error:
        if "invoice_one_open_follow_up" in str(error):
            raise InvoiceError(
                "Hóa đơn này đang có một bản nháp điều chỉnh hoặc thay thế chưa xong."
            ) from None
        raise


def copy_seller(invoice, business):
    for name in SELLER_FIELDS:
        setattr(invoice, f"seller_{name}", getattr(business, name))


def add_demo_business(**fields):
    """Demo data: never overwrites what the admin entered."""
    return BusinessInformation.objects.get_or_create(pk=1, defaults=fields)[1]


def _lock(code):
    invoice = Invoice.objects.select_for_update().filter(code=code).first()
    if invoice is None:
        raise InvoiceError("Không tìm thấy hóa đơn.")
    return invoice


def _require(invoice, statuses, message):
    if invoice.status not in statuses:
        raise InvoiceError(message)


def _required_reason(reason):
    reason = (reason or "").strip()[:200]
    if not reason:
        raise InvoiceError("Hãy nhập lý do.")
    return reason


def _check_complete(invoice):
    """Everything an issued invoice must have. Returns its items."""
    if invoice.customer_type == Invoice.CustomerType.BUSINESS:
        if not (invoice.company_name and invoice.buyer_tax_code):
            raise InvoiceError("Khách hàng doanh nghiệp cần tên công ty và mã số thuế.")
    elif not invoice.buyer_name:
        raise InvoiceError("Hãy nhập tên người mua.")
    order = invoice.order
    if order and order.status == Order.Status.CANCELLED and invoice.kind != Kind.ADJUSTMENT:
        raise InvoiceError("Đơn hàng đã hủy nên không phát hành hóa đơn này.")
    items = list(invoice.items.all())
    if not items:
        raise InvoiceError("Hóa đơn cần ít nhất một dòng hàng hóa, dịch vụ.")
    missing = [item.description for item in items if item.vat_rate is None]
    if missing:
        raise InvoiceError(f"Chưa có thuế suất VAT: {', '.join(missing)}.")
    return items


def _move(invoice, status, action, user, note=""):
    invoice.status = status
    invoice.save(update_fields=["status"])
    _log(invoice, action, user, note)
    return invoice


def _log(invoice, action, user, note=""):
    InvoiceHistory.objects.create(invoice=invoice, action=action, user=user, note=note[:255])


def _stamp_costs(invoice, items, original=None):
    """Store the cost and markup of the moment of sale.

    What was already recorded, on this draft, on the invoice being corrected or
    on the order, wins over today's price table.
    """
    known = {}
    for source in (invoice if invoice.pk else None, original):
        if source is not None:
            for item in source.items.all():
                if item.variant_id and item.cost_price is not None:
                    known.setdefault(item.variant_id, (item.cost_price, item.markup_percent))
    if invoice.order_id:
        for item in invoice.order.items.all():
            if item.cost_price is not None:
                known.setdefault(item.variant_id, (item.cost_price, item.markup_percent))
    variants = {item.variant_id for item in items if item.variant_id}
    known = {**cost_snapshot(variants - known.keys()), **known}
    for item in items:
        item.cost_price, item.markup_percent = known.get(item.variant_id, (None, None))


def _save_signature(invoice, role, *, signer_name, image):
    if signer_name or image:
        InvoiceSignature.objects.update_or_create(
            invoice=invoice, role=role, defaults={"signer_name": signer_name, "image": image}
        )
    else:
        invoice.signatures.filter(role=role).delete()


def _new_code():
    suffix = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
    return f"HD{timezone.localdate():%y%m%d}{suffix}"
