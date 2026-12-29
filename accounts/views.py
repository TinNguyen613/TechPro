"""Views for the accounts app (no business logic here)."""

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, RedirectURLMixin
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.generic import FormView

from orders.selectors import orders_of

from . import services
from .forms import LoginForm, RegisterForm

PAGE_SIZE = 10


class CustomerLoginView(LoginView):
    template_name = "accounts/form.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True
    extra_context = {"title": "Đăng nhập", "is_login": True}


@method_decorator(never_cache, name="dispatch")
class RegisterView(RedirectURLMixin, FormView):
    template_name = "accounts/form.html"
    form_class = RegisterForm
    next_page = "accounts:orders"
    extra_context = {"title": "Đăng ký tài khoản"}

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(self.get_success_url())
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        return super().get_context_data(next=self.get_redirect_url(), **kwargs)

    def form_valid(self, form):
        data = form.cleaned_data
        try:
            user = services.register_customer(
                full_name=data["full_name"], email=data["email"], password=data["password"]
            )
        except services.AccountError as error:
            form.add_error("email", str(error))
            return self.form_invalid(form)
        login(self.request, user)
        messages.success(self.request, "Đã tạo tài khoản.")
        return super().form_valid(form)


@never_cache
@login_required
def order_history(request):
    page = Paginator(orders_of(request.user), PAGE_SIZE).get_page(request.GET.get("page"))
    return render(request, "accounts/orders.html", {"page": page})
