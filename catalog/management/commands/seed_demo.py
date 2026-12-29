from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.services import upsert_demo_customer
from catalog import seed_data, services
from invoices.services import add_demo_business
from inventory.services import upsert_supplier
from orders.seed_history import seed_customer_orders, seed_history
from orders.services import upsert_discount_code
from pricing.seed_costs import seed_costs
from reviews.seed_reviews import seed_reviews


class Command(BaseCommand):
    help = "Nạp dữ liệu demo PCZONE. Chạy lại sẽ đưa giá, tồn kho và mật khẩu admin về ban đầu."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo tạo tài khoản mật khẩu yếu nên chỉ chạy khi DEBUG bật.")

        categories = {}
        for slug, name, parent in seed_data.CATEGORIES:
            categories[slug] = services.upsert_category(
                slug=slug, name=name, parent=categories.get(parent)
            )
        brands = {
            slug: services.upsert_brand(slug=slug, name=name)
            for slug, name in seed_data.BRANDS.items()
        }
        for data in seed_data.PRODUCTS:
            services.upsert_product(
                **{
                    **data,
                    "category": categories[data["category"]],
                    "brand": brands[data["brand"]],
                }
            )
        for data in seed_data.DISCOUNT_CODES:
            upsert_discount_code(**data)
        for name in seed_data.SUPPLIERS:
            upsert_supplier(name=name)
        seed_costs()
        add_demo_business(**seed_data.BUSINESS)
        customer = upsert_demo_customer(
            email="khach@example.com", full_name="Khách Demo", password="khach12345"
        )
        order_count = seed_history() + seed_customer_orders(customer)
        seed_reviews()

        admin, _ = get_user_model().objects.get_or_create(username="admin")
        admin.is_active = admin.is_staff = admin.is_superuser = True
        admin.set_password("admin123")
        admin.save()

        variant_count = sum(len(data["variants"]) for data in seed_data.PRODUCTS)
        self.stdout.write(
            self.style.SUCCESS(
                f"Đã nạp {len(seed_data.PRODUCTS)} sản phẩm, {variant_count} phiên bản, "
                f"{len(seed_data.DISCOUNT_CODES)} mã giảm giá, "
                f"{order_count} đơn mẫu mới. Quản trị: admin / admin123. "
                "Khách: khach@example.com / khach12345"
            )
        )
