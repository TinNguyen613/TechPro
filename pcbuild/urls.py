from django.urls import path

from . import views

app_name = "pcbuild"

urlpatterns = [
    path("", views.builder, name="builder"),
    path("them-vao-gio/", views.add_to_cart, name="add_to_cart"),
]
