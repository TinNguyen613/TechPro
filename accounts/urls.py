from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("", views.order_history, name="orders"),
    path("dang-nhap/", views.CustomerLoginView.as_view(), name="login"),
    path("dang-ky/", views.RegisterView.as_view(), name="register"),
    path("dang-xuat/", LogoutView.as_view(next_page="catalog:home"), name="logout"),
]
