import re

from django import forms

from .models import Order

INPUT_CLASS = (
    "mt-1 block w-full rounded-lg border border-line bg-field px-3 py-2.5 "
    "aria-invalid:border-danger"
)


def normalize_phone(text):
    """Return a Vietnamese phone number as 0xxxxxxxxx, or None if it is not one."""
    phone = re.sub(r"[\s.\-]", "", text)
    phone = re.sub(r"^\+84", "0", phone)
    return phone if re.fullmatch(r"0[0-9]{9,10}", phone) else None


def text_input(widget=forms.TextInput, **attrs):
    return widget(attrs={"class": INPUT_CLASS, **attrs})


class CheckoutForm(forms.Form):
    full_name = forms.CharField(
        label="Họ và tên",
        max_length=100,
        widget=text_input(autocomplete="name"),
        error_messages={"required": "Hãy nhập họ và tên."},
    )
    phone = forms.CharField(
        label="Số điện thoại",
        max_length=20,
        widget=text_input(autocomplete="tel", inputmode="tel"),
        error_messages={"required": "Hãy nhập số điện thoại."},
    )
    email = forms.EmailField(
        label="Email",
        max_length=254,
        widget=text_input(forms.EmailInput, autocomplete="email"),
        error_messages={"required": "Hãy nhập email.", "invalid": "Email không hợp lệ."},
    )
    address = forms.CharField(
        label="Địa chỉ giao hàng",
        max_length=255,
        widget=text_input(autocomplete="street-address"),
        error_messages={"required": "Hãy nhập địa chỉ giao hàng."},
    )
    payment_method = forms.ChoiceField(
        label="Phương thức thanh toán",
        choices=Order.PaymentMethod.choices,
        initial=Order.PaymentMethod.COD,
        widget=forms.RadioSelect,
        error_messages={"required": "Hãy chọn phương thức thanh toán."},
    )
    # Created with the page, so sending the same page twice makes one order.
    idempotency_key = forms.UUIDField(widget=forms.HiddenInput)

    def clean_phone(self):
        phone = normalize_phone(self.cleaned_data["phone"])
        if phone is None:
            raise forms.ValidationError("Số điện thoại không hợp lệ, ví dụ: 0912345678.")
        return phone


class TrackOrderForm(forms.Form):
    code = forms.CharField(
        label="Mã đơn hàng",
        max_length=20,
        widget=text_input(autocomplete="off", placeholder="Ví dụ: TP261228ABCDEF"),
        error_messages={"required": "Hãy nhập mã đơn hàng."},
    )
    contact = forms.CharField(
        label="Số điện thoại hoặc email đã đặt hàng",
        max_length=254,
        widget=text_input(autocomplete="email"),
        error_messages={"required": "Hãy nhập số điện thoại hoặc email."},
    )

    def clean_code(self):
        return self.cleaned_data["code"].upper()

    def clean_contact(self):
        contact = self.cleaned_data["contact"]
        if "@" in contact:
            return contact.lower()
        phone = normalize_phone(contact)
        if phone is None:
            raise forms.ValidationError("Số điện thoại hoặc email không hợp lệ.")
        return phone


class VnpayResultForm(forms.Form):
    result = forms.ChoiceField(choices=[("success", "Thành công"), ("failure", "Thất bại")])
