from django import forms
from django.contrib import admin, messages
from django.db.models import Prefetch
from django.urls import reverse
from django.utils.html import format_html
from django.utils.http import urlencode

from invoices.models import Invoice

from . import services
from .models import DiscountCode, Order, OrderItem, OrderStatusEvent


@admin.register(DiscountCode)
class DiscountCodeAdmin(admin.ModelAdmin):
    list_display = ["code", "kind", "value", "max_discount", "min_subtotal", "is_active"]
    list_filter = ["kind", "is_active"]
    search_fields = ["code"]

    def has_delete_permission(self, request, obj=None):
        return False


class ReadOnlyInline(admin.TabularInline):
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


class OrderItemInline(ReadOnlyInline):
    model = OrderItem
    fields = ["product_name", "variant_name", "sku", "unit_price", "quantity", "line_total"]


class OrderStatusEventInline(ReadOnlyInline):
    model = OrderStatusEvent
    fields = ["status", "created_at"]
    readonly_fields = ["created_at"]


class OrderAdminForm(forms.ModelForm):
    """Offers only the statuses the order may move to next."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "status" in self.fields:
            current = Order.Status(self.instance.status)
            choices = [current, *services.next_statuses(self.instance)]
            self.fields["status"].choices = [(status.value, status.label) for status in choices]


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    form = OrderAdminForm
    list_display = [
        "code", "vat_invoice", "full_name", "phone", "status", "payment_method", "payment_status",
        "total", "created_at",
    ]
    list_filter = ["status", "payment_method", "payment_status", "created_at"]
    search_fields = ["code", "full_name__unaccent", "phone", "email"]
    readonly_fields = [
        "code", "user", "full_name", "phone", "email", "address", "region", "payment_method",
        "payment_status", "discount_code", "subtotal", "discount", "shipping_fee", "total", "created_at",
    ]
    fields = ["code", "status", *readonly_fields[1:]]
    inlines = [OrderItemInline, OrderStatusEventInline]
    actions = ["confirm_bank_transfer"]

    def get_queryset(self, request):
        current = Invoice.objects.filter(kind=Invoice.Kind.ORIGINAL).exclude(
            status=Invoice.Status.CANCELLED
        )
        return super().get_queryset(request).prefetch_related(
            Prefetch("invoices", current, to_attr="current_invoices")
        )

    @admin.display(description="hóa đơn GTGT")
    def vat_invoice(self, order):
        for invoice in order.current_invoices:
            url = reverse("invoices:detail", args=[invoice.code])
            return format_html('<a href="{}">{}</a>', url, invoice.get_status_display())
        if order.status == Order.Status.CANCELLED:
            return "-"
        url = f"{reverse('invoices:create')}?{urlencode({'don-hang': order.code})}"
        return format_html('<a href="{}">+ Xuất hóa đơn</a>', url)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Xác nhận đã nhận tiền chuyển khoản", permissions=["change"])
    def confirm_bank_transfer(self, request, queryset):
        confirmed = 0
        for order in queryset:
            try:
                services.confirm_bank_transfer(order_id=order.pk)
                confirmed += 1
            except services.OrderError as error:
                self.message_user(request, f"{order.code}: {error}", messages.ERROR)
        if confirmed:
            self.message_user(request, f"Đã xác nhận tiền cho {confirmed} đơn.", messages.SUCCESS)

    def get_object(self, request, object_id, from_field=None):
        # The change view runs in a transaction: locking here means the status
        # that is validated is still the current one when it is saved.
        obj = super().get_object(request, object_id, from_field)
        if obj is not None and request.method == "POST":
            obj = Order.objects.select_for_update().get(pk=obj.pk)
        return obj

    def save_model(self, request, obj, form, change):
        if "status" in form.changed_data:
            services.change_status(order_id=obj.pk, new_status=obj.status)
