"""Read-only queries for the orders app."""

from datetime import timedelta

from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from catalog.models import Product, ProductVariant

from .charts import line_chart
from .models import Order, OrderItem

STEPS = [
    Order.Status.PENDING, Order.Status.CONFIRMED, Order.Status.SHIPPING, Order.Status.DELIVERED,
]


def get_order(code):
    return (
        Order.objects.select_related("discount_code")
        .prefetch_related("items", "events")
        .filter(code=code)
        .first()
    )


def find_order(*, code, contact):
    """The order with this code, only if `contact` is its phone number or email."""
    return Order.objects.filter(Q(phone=contact) | Q(email=contact), code=code).first()


def orders_of(user):
    return Order.objects.filter(user=user).prefetch_related("items")


def checkout_defaults(user):
    """What to fill in for a logged-in customer: the details of the latest order."""
    last = Order.objects.filter(user=user).first()
    if last is None:
        return {"full_name": user.get_full_name(), "email": user.email}
    return {name: getattr(last, name) for name in ("full_name", "phone", "email", "address")}


def timeline(order):
    """(label, time) for each step; time is None for steps still to come.

    A cancelled order shows only what really happened.
    """
    events = list(order.events.all())
    if order.status == Order.Status.CANCELLED:
        return [(event.get_status_display(), event.created_at) for event in events]
    times = {event.status: event.created_at for event in events}
    return [(status.label, times.get(status)) for status in STEPS]


def best_sellers(limit=10):
    """Ids of the products sold most, cancelled orders left out."""
    return set(
        OrderItem.objects.exclude(order__status=Order.Status.CANCELLED)
        .values("variant__product")
        .annotate(sold=Sum("quantity"))
        .order_by("-sold", "variant__product")
        .values_list("variant__product", flat=True)[:limit]
    )


def dashboard(today=None):
    """Figures for the last 7 days, compared with the 7 days before.

    Cancelled orders never count. Revenue is money received: the total of paid
    orders, by the day they were placed.
    """
    today = today or timezone.localdate()
    current = _period_totals(today - timedelta(days=6), today)
    previous = _period_totals(today - timedelta(days=13), today - timedelta(days=7))
    return {
        "tiles": [
            {
                "label": label,
                "value": current[key],
                "unit": unit,
                "change": _percent_change(current[key], previous[key]),
            }
            for key, label, unit in (
                ("revenue", "Doanh thu", "đ"),
                ("orders", "Đơn hàng", ""),
                ("customers", "Khách hàng", ""),
            )
        ],
        "active_products": Product.objects.filter(is_active=True).count(),
        "sold_out_variants": ProductVariant.objects.filter(
            is_active=True, product__is_active=True, on_hand__lte=F("reserved")
        ).count(),
        "chart": line_chart(_daily_revenue(today)),
        "categories": _category_shares(today - timedelta(days=6), today),
    }


def _orders_between(first, last):
    return Order.objects.filter(created_at__date__range=(first, last)).exclude(
        status=Order.Status.CANCELLED
    )


def _period_totals(first, last):
    totals = _orders_between(first, last).aggregate(
        orders=Count("pk"),
        customers=Count("email", distinct=True),
        revenue=Sum("total", filter=Q(payment_status=Order.PaymentStatus.PAID)),
    )
    return {**totals, "revenue": totals["revenue"] or 0}


def _percent_change(current, previous):
    return round((current - previous) * 100 / previous) if previous else None


def _daily_revenue(today):
    first = today - timedelta(days=6)
    revenue = dict(
        _orders_between(first, today)
        .filter(payment_status=Order.PaymentStatus.PAID)
        .order_by()
        .values_list(TruncDate("created_at"))
        .annotate(Sum("total"))
    )
    days = [first + timedelta(days=offset) for offset in range(7)]
    return [(day, revenue.get(day, 0)) for day in days]


def _category_shares(first, last, limit=5):
    """Units sold per category, largest first; the tail is folded into "Khác"."""
    rows = list(
        OrderItem.objects.filter(order__in=_orders_between(first, last))
        .order_by()
        .values_list("variant__product__category__name")
        .annotate(units=Sum("quantity"))
        .order_by("-units", "variant__product__category__name")
    )
    if len(rows) > limit + 1:
        rows = [*rows[:limit], ("Khác", sum(units for _, units in rows[limit:]))]
    total = sum(units for _, units in rows)
    highest = max((units for _, units in rows), default=0)
    return [
        {
            "name": name,
            "units": units,
            "percent": round(units * 100 / total),
            "width": round(units * 100 / highest),
        }
        for name, units in rows
    ]
