"""Made-up orders for the last two weeks, so the demo dashboard has data.

Every day's orders depend only on its date, so running seed_demo again adds the
days that are missing and leaves existing orders alone.
"""

import random
from datetime import datetime, time, timedelta

from django.utils import timezone

from catalog.models import ProductVariant

from .models import Order, Region
from .services import record_past_order

DAYS = 14
# Cheaper things sell more often.
SKUS = [
    *["MOUSE-G102-BK", "MOUSE-M170-BK", "INK-EPSON-003-BK", "INK-CANON-325", "RAM-KF-D4-16"] * 3,
    *["KB-G413-CB", "KB-K2-RED", "SSD-NV2-1TB", "INK-HP-136A", "PRN-LBP6030"] * 2,
    "MON-U2424H", "PRN-L3250", "CPU-I5-12400F-BOX", "GPU-ASUS-4060-BK", "PSU-CV550",
]


def seed_history(now=None):
    """Create the missing demo orders and return how many were added."""
    now = now or timezone.localtime()
    variants = {variant.sku: variant for variant in
                ProductVariant.objects.select_related("product").filter(sku__in=SKUS)}
    added = 0
    for age in range(DAYS - 1, -1, -1):
        day = now.date() - timedelta(days=age)
        rng = random.Random(f"techpro-{day}")
        count = rng.randint(4, 6) if age < 7 else rng.randint(3, 5)
        for number in range(1, count + 1):
            added += _add_order(rng, now, day, age, number, count, variants)
    return added


def _add_order(rng, now, day, age, number, count, variants):
    midnight = timezone.make_aware(datetime.combine(day, time()))
    if age:
        placed_at = midnight + timedelta(minutes=rng.randint(8 * 60, 20 * 60))
    else:
        placed_at = midnight + (now - midnight) * number / (count + 1)

    skus = sorted(set(rng.choices(SKUS, k=rng.randint(1, 3))))
    customer = rng.randint(1, 30)
    cancelled = age == 5 and number == 1
    # Recent orders are prepaid; older ones are delivered, so cash was collected.
    prepaid = age < 3 or rng.random() < 0.4
    status = Order.Status
    if cancelled:
        prepaid = False
        steps = [(status.PENDING, 0), (status.CANCELLED, 3)]
    elif age >= 3:
        steps = [(status.PENDING, 0), (status.CONFIRMED, 2), (status.SHIPPING, 20),
                 (status.DELIVERED, 48)]
    elif age:
        steps = [(status.PENDING, 0), (status.CONFIRMED, 1), (status.SHIPPING, 3)]
    else:
        steps = [(status.PENDING, 0)]

    return record_past_order(
        code=f"DEMO{day:%y%m%d}-{number:02d}",
        lines=[(variants[sku], rng.randint(1, 2)) for sku in skus],
        events=[(step, min(placed_at + timedelta(hours=hours), now)) for step, hours in steps],
        paid=not cancelled,
        region=rng.choice(Region.values),
        full_name=f"Khách demo {customer:02d}",
        phone=f"09000000{customer:02d}",
        email=f"khach{customer:02d}@example.com",
        address="Địa chỉ demo",
        payment_method=Order.PaymentMethod.VNPAY if prepaid else Order.PaymentMethod.COD,
    )


# (code, days ago, status, [(sku, quantity)]); delivered items can be reviewed.
CUSTOMER_ORDERS = [
    ("DEMO-KHACH-1", 12, Order.Status.DELIVERED, [("KB-G413-CB", 1)]),
    ("DEMO-KHACH-2", 5, Order.Status.DELIVERED, [("PRN-L3250", 1), ("INK-EPSON-003-BK", 2)]),
    ("DEMO-KHACH-3", 1, Order.Status.SHIPPING, [("SSD-NV2-1TB", 1)]),
]


def seed_customer_orders(user, now=None):
    """Give the demo customer an order history; return how many orders were added."""
    now = now or timezone.localtime()
    path = [Order.Status.PENDING, Order.Status.CONFIRMED, Order.Status.SHIPPING,
            Order.Status.DELIVERED]
    added = 0
    for code, age, status, lines in CUSTOMER_ORDERS:
        placed_at = now - timedelta(days=age)
        steps = path[: path.index(status) + 1]
        added += record_past_order(
            code=code,
            lines=[(ProductVariant.objects.select_related("product").get(sku=sku), quantity)
                   for sku, quantity in lines],
            events=[(step, placed_at + timedelta(hours=8 * index))
                    for index, step in enumerate(steps)],
            paid=True,
            region=Region.CENTRAL,
            user=user,
            full_name=user.get_full_name(),
            phone="0912345678",
            email=user.email,
            address="1 Lê Lợi, Tuy Hòa",
            payment_method=Order.PaymentMethod.VNPAY,
        )
    return added
