from django import forms

from orders.models import Region

from .models import MAX_QUANTITY


class QuantityForm(forms.Form):
    quantity = forms.IntegerField(
        min_value=1,
        max_value=MAX_QUANTITY,
        error_messages={
            "required": "Hãy nhập số lượng.",
            "invalid": "Số lượng phải là số nguyên.",
            "min_value": "Số lượng tối thiểu là 1.",
            "max_value": f"Mỗi sản phẩm chỉ được mua tối đa {MAX_QUANTITY}.",
        },
    )


class AddItemForm(QuantityForm):
    sku = forms.CharField(max_length=50, error_messages={"required": "Hãy chọn sản phẩm."})


class DiscountForm(forms.Form):
    code = forms.CharField(
        max_length=30,
        error_messages={
            "required": "Hãy nhập mã giảm giá.",
            "max_length": "Mã giảm giá không tồn tại.",
        },
    )


class RegionForm(forms.Form):
    region = forms.ChoiceField(
        choices=Region.choices, error_messages={"invalid_choice": "Khu vực không hợp lệ."}
    )
