from django.contrib import admin

from .forms import BusinessInformationForm
from .models import BusinessInformation


@admin.register(BusinessInformation)
class BusinessInformationAdmin(admin.ModelAdmin):
    form = BusinessInformationForm
    fields = [
        "name", "tax_code", "address", "phone", "email", "representative", "bank_account",
        "logo_file", "remove_logo",
    ]

    def has_add_permission(self, request):
        return super().has_add_permission(request) and not BusinessInformation.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        obj.pk = 1
        if form.cleaned_data["remove_logo"]:
            obj.logo = b""
        if form.cleaned_data["logo_file"]:
            obj.logo = form.cleaned_data["logo_file"]
        super().save_model(request, obj, form, change)
