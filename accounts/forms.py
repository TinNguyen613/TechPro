from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password

from orders.forms import text_input


class LoginForm(AuthenticationForm):
    username = forms.CharField(label="Email", widget=text_input(autocomplete="email"))
    password = forms.CharField(
        label="Mật khẩu",
        strip=False,
        widget=text_input(forms.PasswordInput, autocomplete="current-password"),
    )
    error_messages = {
        "invalid_login": "Email hoặc mật khẩu không đúng.",
        "inactive": "Tài khoản này đã bị khóa.",
    }

    def clean_username(self):
        return self.cleaned_data["username"].lower()


class RegisterForm(forms.Form):
    full_name = forms.CharField(
        label="Họ và tên", max_length=100, widget=text_input(autocomplete="name")
    )
    # The email is also the username, which holds 150 characters.
    email = forms.EmailField(
        label="Email", max_length=150, widget=text_input(forms.EmailInput, autocomplete="email")
    )
    password = forms.CharField(
        label="Mật khẩu (ít nhất 8 ký tự)",
        strip=False,
        max_length=128,
        widget=text_input(forms.PasswordInput, autocomplete="new-password"),
    )
    password_again = forms.CharField(
        label="Nhập lại mật khẩu",
        strip=False,
        max_length=128,
        widget=text_input(forms.PasswordInput, autocomplete="new-password"),
    )

    def clean_password(self):
        validate_password(self.cleaned_data["password"])
        return self.cleaned_data["password"]

    def clean(self):
        data = super().clean()
        if "password" in data and data["password"] != data.get("password_again"):
            self.add_error("password_again", "Hai mật khẩu không giống nhau.")
        return data
