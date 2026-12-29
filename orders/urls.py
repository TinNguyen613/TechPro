from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    path("thanh-toan/", views.checkout, name="checkout"),
    path("tra-cuu-don-hang/", views.track, name="track"),
    path("don-hang/<slug:code>/", views.order_detail, name="detail"),
    path("don-hang/<slug:code>/hoa-don/", views.invoice, name="invoice"),
    path("don-hang/<slug:code>/vnpay/", views.vnpay, name="vnpay"),
]
