from django.contrib import admin

from .models import PricingConfiguration


@admin.register(PricingConfiguration)
class PricingConfigurationAdmin(admin.ModelAdmin):
    fields = [
        "low_limit", "high_limit", "low_markup", "middle_markup", "high_markup",
        "shipping_vat_rate",
    ]

    def has_add_permission(self, request):
        return super().has_add_permission(request) and not PricingConfiguration.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        obj.pk = 1
        super().save_model(request, obj, form, change)
