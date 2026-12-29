from django.contrib import admin


class TechproAdminSite(admin.AdminSite):
    site_header = "Quản trị Techpro"
    site_title = "Techpro"
    index_title = "Tổng quan"
    index_template = "admin/dashboard.html"

    def index(self, request, extra_context=None):
        from orders.selectors import dashboard  # models are not ready at import time

        context = dict(extra_context or {})
        if request.user.has_perm("orders.view_order"):
            context["dashboard"] = dashboard()
        return super().index(request, context)
