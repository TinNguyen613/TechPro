from django import forms

from orders.forms import text_input

from .models import Review


class ReviewForm(forms.Form):
    rating = forms.TypedChoiceField(
        label="Số sao",
        choices=Review.Rating.choices,
        coerce=int,
        widget=text_input(forms.Select),
        error_messages={
            "required": "Hãy chọn số sao.",
            "invalid_choice": "Số sao phải từ 1 đến 5.",
        },
    )
    comment = forms.CharField(
        label="Nhận xét (không bắt buộc)",
        required=False,
        max_length=1000,
        widget=text_input(forms.Textarea, rows=3),
        error_messages={"max_length": "Nhận xét dài tối đa 1000 ký tự."},
    )
