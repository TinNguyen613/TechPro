from django import forms

from catalog.models import ProductVariant

from .fields import NumberField, percent_input
from .models import MAX_COST, MAX_MARKUP

ROW_FIELDS = ["variant", "cost_price", "markup_percent", "vat_rate", "quantity"]


class PriceRowForm(forms.Form):
    variant = forms.ModelChoiceField(ProductVariant.objects.select_related("product"))
    cost_price = NumberField(
        lowest=1, highest=MAX_COST, message="Giá vốn phải lớn hơn 0 và không quá 10 tỷ.",
        error_messages={"required": "Hãy nhập giá vốn."},
    )
    markup_percent = percent_input(MAX_MARKUP, required=False)
    vat_rate = percent_input(required=False)
    quantity = NumberField(
        lowest=1, highest=100_000, message="Số lượng phải từ 1 đến 100.000.",
        error_messages={"required": "Hãy nhập số lượng."},
    )
