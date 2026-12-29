"""Read-only queries for the invoices app."""

from django.db.models import Count, Q

from catalog.models import ProductVariant
from orders.models import Order
from pricing.selectors import costs_for, get_configuration

from .formatting import plain_number
from .models import BusinessInformation, Invoice

PAYMENT_METHODS = {
    Order.PaymentMethod.COD: Invoice.PaymentMethod.CASH,
    Order.PaymentMethod.BANK: Invoice.PaymentMethod.TRANSFER,
    Order.PaymentMethod.VNPAY: Invoice.PaymentMethod.TRANSFER,
}


def get_business():
    return BusinessInformation.objects.first()


def get_invoice(code):
    return (
        Invoice.objects.select_related("order", "original", "created_by")
        .prefetch_related("items__variant", "signatures", "history__user", "follow_ups")
        .filter(code=code)
        .first()
    )


def list_invoices(*, query="", status="", first_day=None, last_day=None):
    invoices = Invoice.objects.select_related("order").annotate(item_count=Count("items"))
    if query:
        invoices = invoices.filter(
            Q(code__icontains=query)
            | Q(order__code__icontains=query)
            | Q(buyer_tax_code__startswith=query)
            | Q(buyer_name__unaccent__icontains=query)
            | Q(company_name__unaccent__icontains=query)
        )
    if status:
        invoices = invoices.filter(status=status)
    if first_day:
        invoices = invoices.filter(created_at__date__gte=first_day)
    if last_day:
        invoices = invoices.filter(created_at__date__lte=last_day)
    return invoices.order_by("-created_at", "-id")


def invoice_of(order):
    """The order's own invoice, not counting cancelled ones and corrections."""
    return (
        Invoice.objects.filter(order=order, kind=Invoice.Kind.ORIGINAL)
        .exclude(status=Invoice.Status.CANCELLED)
        .first()
    )


def published_invoices(order):
    """What the customer may see: every invoice of the order that was issued."""
    return Invoice.objects.filter(order=order, issued_at__isnull=False)


def buyer_from_order(order):
    return {
        "customer_type": Invoice.CustomerType.INDIVIDUAL,
        "buyer_name": order.full_name,
        "buyer_address": order.address,
        "buyer_email": order.email,
        "buyer_phone": order.phone,
        "payment_method": PAYMENT_METHODS[order.payment_method],
        "includes_vat": True,
        "input_discount": order.discount,
    }


def lines_from_order(order):
    """Shop prices contain VAT; the rate of each product comes from the price table."""
    items = list(order.items.all())
    costs = costs_for([item.variant_id for item in items])
    lines = [
        {
            "variant_id": item.variant_id,
            "description": f"{item.product_name} ({item.variant_name})",
            "unit": "Cái",
            "quantity": item.quantity,
            "input_price": item.unit_price,
            "vat_rate": costs[item.variant_id].vat_rate if item.variant_id in costs else None,
        }
        for item in items
    ]
    if order.shipping_fee:
        lines.append(
            {
                "variant_id": None,
                "description": "Phí vận chuyển",
                "unit": "Lần",
                "quantity": 1,
                "input_price": order.shipping_fee,
                "vat_rate": get_configuration().shipping_vat_rate,
            }
        )
    return lines


def products_for_lines():
    """Product choices for the invoice form: shop prices, never costs."""
    variants = list(
        ProductVariant.objects.filter(is_active=True, product__is_active=True)
        .select_related("product")
        .order_by("product__name", "pk")
    )
    costs = costs_for([variant.pk for variant in variants])
    return [
        {
            "id": variant.pk,
            "sku": variant.sku,
            "name": f"{variant.product.name} ({variant.name})",
            "price": variant.sale_price,
            "vat": plain_number(costs[variant.pk].vat_rate) if variant.pk in costs else "",
        }
        for variant in variants
    ]


def lines_from_price_table(rows):
    """Planned prices, before VAT, of the given price table rows."""
    return [
        {
            "variant_id": row.variant_id,
            "description": f"{row.variant.product.name} ({row.variant.name})",
            "unit": "Cái",
            "quantity": row.quantity,
            "input_price": row.price,
            "vat_rate": row.vat_rate,
        }
        for row in rows
    ]


def lines_of(invoice):
    fields = ["variant_id", "description", "unit", "quantity", "input_price", "vat_rate"]
    return [{name: getattr(item, name) for name in fields} for item in invoice.items.all()]


def profit(invoice):
    """Internal figures; None when the cost of a product line is unknown."""
    items = list(invoice.items.all())
    if any(item.variant_id and item.cost_price is None for item in items):
        return None
    cost = sum(item.cost_price * item.quantity for item in items if item.cost_price is not None)
    return {"cost": cost, "profit": invoice.taxable_total - cost}
