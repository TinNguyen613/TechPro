from django.apps import AppConfig
from django.db.models.signals import post_migrate

STAFF_GROUP = "Nhân viên hóa đơn"
STAFF_PERMISSIONS = ["add_invoice", "change_invoice", "view_invoice", "view_order"]


def create_staff_group(sender, using, **kwargs):
    """Give the shop a ready-made role; one that exists is left as the admin set it."""
    from django.contrib.auth.models import Group, Permission

    group, created = Group.objects.using(using).get_or_create(name=STAFF_GROUP)
    if created:
        group.permissions.set(
            Permission.objects.using(using).filter(
                codename__in=STAFF_PERMISSIONS, content_type__app_label__in=["invoices", "orders"]
            )
        )


class InvoicesConfig(AppConfig):
    name = "invoices"
    verbose_name = "Hóa đơn GTGT"

    def ready(self):
        post_migrate.connect(create_staff_group, sender=self)
