from django import forms

from catalog.models import ProductVariant
from orders.forms import INPUT_CLASS, normalize_phone, text_input
from pricing.fields import NumberField, percent_input

from .images import ImageError, clean_png, signature_from_data_url
from .models import BusinessInformation, Invoice, tax_code_validator

LINE_FIELDS = ["variant_id", "description", "unit", "quantity", "input_price", "vat_rate"]
MAX_LINES = 200


class BuyerForm(forms.Form):
    """Who the invoice is for; customers fill in the same fields as staff."""

    customer_type = forms.ChoiceField(
        label="Loại khách hàng", choices=Invoice.CustomerType.choices,
        initial=Invoice.CustomerType.INDIVIDUAL, widget=forms.RadioSelect,
    )
    buyer_name = forms.CharField(
        label="Tên người mua", max_length=100, required=False, widget=text_input()
    )
    company_name = forms.CharField(
        label="Tên công ty/đơn vị", max_length=200, required=False, widget=text_input()
    )
    buyer_tax_code = forms.CharField(
        label="Mã số thuế", max_length=14, required=False, validators=[tax_code_validator],
        widget=text_input(inputmode="numeric"),
    )
    buyer_address = forms.CharField(
        label="Địa chỉ", max_length=255, widget=text_input(),
        error_messages={"required": "Hãy nhập địa chỉ."},
    )
    buyer_email = forms.EmailField(
        label="Email nhận hóa đơn", max_length=254, required=False,
        widget=text_input(forms.EmailInput),
    )
    buyer_phone = forms.CharField(
        label="Số điện thoại", max_length=20, required=False, widget=text_input(inputmode="tel")
    )

    def clean_buyer_phone(self):
        text = self.cleaned_data["buyer_phone"]
        phone = normalize_phone(text) if text else ""
        if phone is None:
            raise forms.ValidationError("Số điện thoại không hợp lệ.")
        return phone

    def clean(self):
        data = super().clean()
        if data.get("customer_type") == Invoice.CustomerType.BUSINESS:
            for name, message in (
                ("company_name", "Hãy nhập tên công ty."),
                ("buyer_tax_code", "Hãy nhập mã số thuế."),
            ):
                if not data.get(name) and name not in self.errors:
                    self.add_error(name, message)
        elif not data.get("buyer_name") and "buyer_name" not in self.errors:
            self.add_error("buyer_name", "Hãy nhập tên người mua.")
        return data


class InvoiceForm(BuyerForm):
    payment_method = forms.ChoiceField(
        label="Hình thức thanh toán", choices=Invoice.PaymentMethod.choices,
        widget=forms.Select(attrs={"class": INPUT_CLASS}),
    )
    includes_vat = forms.BooleanField(label="Đơn giá đã gồm VAT", required=False)
    input_discount = NumberField(
        label="Chiết khấu (đ)", lowest=0, highest=10**12, required=False,
        message="Chiết khấu không hợp lệ.", widget=text_input(inputmode="numeric"),
    )
    seller_signer = forms.CharField(
        label="Tên người ký", max_length=100, required=False, widget=text_input()
    )
    seller_image = forms.CharField(required=False, widget=forms.HiddenInput)
    buyer_signer = forms.CharField(
        label="Tên người ký", max_length=100, required=False, widget=text_input()
    )
    buyer_image = forms.CharField(required=False, widget=forms.HiddenInput)

    def clean_seller_image(self):
        return self._signature("seller_image")

    def clean_buyer_image(self):
        return self._signature("buyer_image")

    def _signature(self, name):
        try:
            return signature_from_data_url(self.cleaned_data[name])
        except ImageError as error:
            raise forms.ValidationError(str(error)) from None

    def clean(self):
        data = super().clean()
        for role in ("buyer", "seller"):
            if data.get(f"{role}_image") and not data.get(f"{role}_signer"):
                self.add_error(f"{role}_signer", "Hãy nhập tên người ký.")
        return data

    def signatures(self):
        return {
            role: {
                "signer_name": self.cleaned_data[f"{role}_signer"],
                "image": self.cleaned_data[f"{role}_image"],
            }
            for role in ("buyer", "seller")
        }


class LineForm(forms.Form):
    variant_id = forms.ModelChoiceField(ProductVariant.objects.all(), required=False)
    description = forms.CharField(
        max_length=255, error_messages={"required": "Hãy nhập tên hàng hóa, dịch vụ."}
    )
    unit = forms.CharField(max_length=20, error_messages={"required": "Hãy nhập đơn vị tính."})
    quantity = NumberField(
        lowest=-100_000, highest=100_000, message="Số lượng không hợp lệ.",
        error_messages={"required": "Hãy nhập số lượng."},
    )
    input_price = NumberField(
        lowest=0, highest=10**11, places=2, message="Đơn giá không hợp lệ.",
        error_messages={"required": "Hãy nhập đơn giá."},
    )
    vat_rate = percent_input(required=False)

    def clean_variant_id(self):
        variant = self.cleaned_data["variant_id"]
        return variant.pk if variant else None

    def clean_quantity(self):
        quantity = int(self.cleaned_data["quantity"])
        if not quantity:
            raise forms.ValidationError("Số lượng phải khác 0.")
        return quantity


class InvoiceFilterForm(forms.Form):
    q = forms.CharField(max_length=100, required=False)
    status = forms.ChoiceField(choices=[("", "Tất cả"), *Invoice.Status.choices], required=False)
    first_day = forms.DateField(required=False)
    last_day = forms.DateField(required=False)


class BusinessInformationForm(forms.ModelForm):
    logo_file = forms.ImageField(
        label="Logo", required=False,
        help_text="PNG, JPG hoặc WEBP, tối đa 1 MB. Để trống thì dùng logo PCZONE có sẵn.",
    )
    remove_logo = forms.BooleanField(label="Bỏ logo đã tải lên", required=False)

    class Meta:
        model = BusinessInformation
        fields = [
            "name", "tax_code", "address", "phone", "email", "representative", "bank_account",
        ]

    def clean_logo_file(self):
        upload = self.cleaned_data["logo_file"]
        if not upload:
            return None
        try:
            return clean_png(upload.read(), (800, 400))
        except ImageError as error:
            raise forms.ValidationError(str(error)) from None
