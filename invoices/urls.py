from django.urls import path

from . import views

app_name = "invoices"

urlpatterns = [
    path("quan-ly/hoa-don/", views.invoice_list, name="list"),
    path("quan-ly/hoa-don/moi/", views.create, name="create"),
    path("quan-ly/hoa-don/xem-truoc/", views.preview, name="preview"),
    path("quan-ly/hoa-don/tinh-tien/", views.amounts, name="amounts"),
    path("quan-ly/hoa-don/<slug:code>/", views.detail, name="detail"),
    path("quan-ly/hoa-don/<slug:code>/sua/", views.edit, name="edit"),
    path("quan-ly/hoa-don/<slug:code>/xu-ly/", views.act, name="act"),
    path("quan-ly/hoa-don/<slug:code>/pdf/", views.pdf, name="pdf"),
    path("quan-ly/hoa-don/<slug:code>/xml/", views.xml, name="xml"),
    path("don-hang/<slug:code>/hoa-don-gtgt/", views.customer_page, name="customer"),
    path(
        "don-hang/<slug:code>/hoa-don-gtgt/<slug:invoice_code>/",
        views.customer_document,
        name="customer_document",
    ),
    path(
        "don-hang/<slug:code>/hoa-don-gtgt/<slug:invoice_code>/pdf/",
        views.customer_pdf,
        name="customer_pdf",
    ),
]
