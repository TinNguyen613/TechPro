from django.contrib.admin.apps import AdminConfig


class TechproAdminConfig(AdminConfig):
    default_site = "techpro.admin_site.TechproAdminSite"
