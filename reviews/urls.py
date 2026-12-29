from django.urls import path

from . import views

app_name = "reviews"

urlpatterns = [path("san-pham/<slug:slug>/danh-gia/", views.submit, name="submit")]
