from django.urls import path

from . import views

app_name = "catalog"

urlpatterns = [
    path("", views.home, name="home"),
    path("san-pham/", views.product_list, name="product_list"),
    path("san-pham/<slug:slug>/", views.product_detail, name="product_detail"),
    path("yeu-thich/", views.favorites, name="favorites"),
    path("yeu-thich/<slug:slug>/", views.toggle_favorite, name="toggle_favorite"),
]
