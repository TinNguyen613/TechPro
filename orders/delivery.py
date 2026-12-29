"""Estimated delivery dates. They are derived, so they are not stored on the order."""

from datetime import timedelta

from .models import Region

# Shortest and longest delivery time in days; the shop is in central Vietnam.
DELIVERY_DAYS = {Region.CENTRAL: (1, 2), Region.SOUTH: (2, 4), Region.NORTH: (3, 5)}


def estimate_delivery(region, placed_on):
    """The first and last day on which an order placed on `placed_on` should arrive."""
    return tuple(placed_on + timedelta(days=days) for days in DELIVERY_DAYS[region])
