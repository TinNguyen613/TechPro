from django.urls import path

from . import views

app_name = "cart"

urlpatterns = [
    path("", views.cart_detail, name="detail"),
    path("them/", views.add, name="add"),
    path("<int:item_id>/so-luong/", views.update, name="update"),
    path("<int:item_id>/xoa/", views.remove, name="remove"),
    path("ma-giam-gia/", views.apply_discount, name="apply_discount"),
    path("ma-giam-gia/xoa/", views.remove_discount, name="remove_discount"),
    path("khu-vuc/", views.set_region, name="set_region"),
]
