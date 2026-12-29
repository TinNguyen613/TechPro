from django import forms

from .models import Brand, Category
from .selectors import SORTS

MAX_PRICE = 10**12


class ProductFilterForm(forms.Form):
    """Validates the list page query string. Invalid fields are simply not applied."""

    q = forms.CharField(required=False, max_length=100)
    category = forms.ModelChoiceField(
        Category.objects.all(),
        to_field_name="slug",
        required=False,
        error_messages={"invalid_choice": "Danh mục không tồn tại."},
    )
    brand = forms.ModelMultipleChoiceField(
        Brand.objects.all(),
        to_field_name="slug",
        required=False,
        error_messages={"invalid_choice": "Hãng không tồn tại."},
    )
    price_min = forms.IntegerField(required=False, min_value=0, max_value=MAX_PRICE)
    price_max = forms.IntegerField(required=False, min_value=0, max_value=MAX_PRICE)
    sort = forms.ChoiceField(
        required=False, choices=[(key, label) for key, (label, _) in SORTS.items()]
    )

    def clean(self):
        data = super().clean()
        low, high = data.get("price_min"), data.get("price_max")
        if low is not None and high is not None and low > high:
            self.add_error("price_min", "Giá từ phải nhỏ hơn hoặc bằng giá đến.")
            data.pop("price_max", None)
        return data
