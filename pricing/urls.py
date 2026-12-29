from django.urls import path

from . import views

app_name = "pricing"

urlpatterns = [path("quan-ly/bang-gia/", views.price_table, name="table")]
