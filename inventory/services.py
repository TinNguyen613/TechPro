"""All writes for the inventory app."""

from django.db import transaction

from catalog.services import lock_variants

from .models import StockReceipt, StockReceiptItem, Supplier


class ReceiptError(Exception):
    pass


def upsert_supplier(*, name, phone=""):
    supplier, _ = Supplier.objects.update_or_create(name=name, defaults={"phone": phone})
    return supplier


@transaction.atomic
def create_receipt(*, supplier, received_on, note, lines, created_by):
    """Record a receipt and add its goods to stock in one transaction.

    `lines` is a list of (variant_id, quantity, unit_cost), one per variant.
    """
    variant_ids = [variant_id for variant_id, _, _ in lines]
    if not lines or len(set(variant_ids)) != len(variant_ids):
        raise ReceiptError("Phiếu cần ít nhất một sản phẩm và mỗi sản phẩm chỉ nhập một dòng.")

    # Same lock as placing an order, so neither can overwrite the other's stock.
    variants = lock_variants(variant_ids)
    receipt = StockReceipt.objects.create(
        supplier=supplier,
        received_on=received_on,
        note=note,
        total=sum(quantity * unit_cost for _, quantity, unit_cost in lines),
        created_by=created_by,
    )
    for variant_id, quantity, unit_cost in lines:
        StockReceiptItem.objects.create(
            receipt=receipt,
            variant_id=variant_id,
            quantity=quantity,
            unit_cost=unit_cost,
            line_total=quantity * unit_cost,
        )
        variants[variant_id].on_hand += quantity
        variants[variant_id].save(update_fields=["on_hand"])
    return receipt
