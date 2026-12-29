from django.contrib import admin

from . import services
from .models import StockReceipt, StockReceiptItem, Supplier


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ["name", "phone"]
    search_fields = ["name__unaccent"]


class StockReceiptItemInline(admin.TabularInline):
    model = StockReceiptItem
    fields = ["variant", "quantity", "unit_cost", "line_total"]
    readonly_fields = ["line_total"]
    autocomplete_fields = ["variant"]
    extra = 0
    min_num = 1

    def get_formset(self, request, obj=None, **kwargs):
        return super().get_formset(request, obj, validate_min=True, **kwargs)


@admin.register(StockReceipt)
class StockReceiptAdmin(admin.ModelAdmin):
    """Receipts are created here and then stay read-only: stock has already moved."""

    list_display = ["code", "supplier", "received_on", "total", "created_by", "note"]
    list_filter = ["supplier", "received_on"]
    list_select_related = ["supplier", "created_by"]
    search_fields = ["supplier__name__unaccent", "note__unaccent", "items__variant__sku"]
    inlines = [StockReceiptItemInline]

    class Media:
        js = ["inventory/receipt.js"]

    @admin.display(description="mã phiếu", ordering="pk")
    def code(self, receipt):
        return receipt.code

    def get_fields(self, request, obj=None):
        fields = ["supplier", "received_on", "note"]
        return [*fields, "total", "created_by", "created_at"] if obj else fields

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        """Nothing yet: the receipt is saved together with its items below."""

    def save_related(self, request, form, formsets, change):
        items = formsets[0].save(commit=False)
        receipt = services.create_receipt(
            supplier=form.instance.supplier,
            received_on=form.instance.received_on,
            note=form.instance.note,
            lines=[(item.variant_id, item.quantity, item.unit_cost) for item in items],
            created_by=request.user,
        )
        form.instance.pk = receipt.pk  # used by the admin log and success message
