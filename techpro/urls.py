from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("tai-khoan/", include("accounts.urls")),
    path("gio-hang/", include("cart.urls")),
    path("lap-rap-pc/", include("pcbuild.urls")),
    path("", include("orders.urls")),
    path("", include("pricing.urls")),
    path("", include("invoices.urls")),
    path("", include("reviews.urls")),
    path("", include("catalog.urls")),
]
