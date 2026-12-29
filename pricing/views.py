"""Views for the pricing app (no business logic here). Admin only: they show costs."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied, SuspiciousOperation
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from catalog.models import ProductVariant
from techpro.access import staff_permission

from . import selectors, services
from .fields import read_rows
from .forms import ROW_FIELDS, PriceRowForm


@require_http_methods(["GET", "POST"])
@staff_permission("pricing.change_variantcost")
def price_table(request):
    if request.method == "POST":
        try:
            submitted = read_rows(request.POST, "row", ROW_FIELDS)
        except ValueError as error:
            raise SuspiciousOperation(str(error)) from None
        forms = [PriceRowForm(row) for row in submitted]
        if all([form.is_valid() for form in forms]):
            return _save(request, forms)
        messages.error(request, "Chưa lưu. Hãy sửa các dòng được đánh dấu.")
        rows = _submitted_rows(forms)
    else:
        rows = [
            {
                "variant": row.variant,
                "cost_price": row.cost_price,
                "markup_percent": row.markup_percent,
                "vat_rate": row.vat_rate,
                "quantity": row.quantity,
            }
            for row in selectors.price_table()
        ]

    variants = ProductVariant.objects.select_related("product__category")
    return render(
        request,
        "backoffice/price_table.html",
        {
            "rows": rows,
            "configuration": selectors.get_configuration(),
            "products": [
                {
                    "id": variant.pk,
                    "name": f"{variant.product.name} ({variant.name})",
                    "sku": variant.sku,
                    "category": variant.product.category.name,
                }
                for variant in variants.order_by("product__name", "pk")
            ],
            "categories": sorted({variant.product.category.name for variant in variants}),
        },
    )


def _save(request, forms):
    rows = {}
    for form in forms:
        fields = dict(form.cleaned_data)
        rows[fields.pop("variant").pk] = fields
    services.save_price_table(rows=rows, user=request.user)
    messages.success(request, f"Đã lưu bảng giá ({len(rows)} sản phẩm).")

    if "publish" in request.POST:
        if not request.user.has_perm("catalog.change_productvariant"):
            raise PermissionDenied
        selected = [
            int(pk) for pk in request.POST.getlist("selected") if pk.isdecimal() and int(pk) in rows
        ]
        try:
            changed = services.publish_prices(variant_ids=selected, user=request.user)
            messages.success(request, f"Đã đổi giá bán trên web của {changed} sản phẩm.")
        except services.PricingError as error:
            messages.error(request, f"Chưa đổi giá trên web. {error}")
    return redirect("pricing:table")


def _submitted_rows(forms):
    """What the admin typed, with the errors to show next to it."""
    ids = [form.data["variant"] for form in forms if form.data["variant"].isdecimal()]
    variants = ProductVariant.objects.select_related("product__category").in_bulk(ids)
    return [
        {
            **form.data,
            "variant": variants[int(form.data["variant"])],
            "errors": [error for errors in form.errors.values() for error in errors],
        }
        for form in forms
        if form.data["variant"].isdecimal() and int(form.data["variant"]) in variants
    ]
