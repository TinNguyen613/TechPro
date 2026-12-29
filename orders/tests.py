import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from datetime import time as clock
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction
from django.test import SimpleTestCase, TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from cart.models import Cart
from cart.services import add_item, apply_discount, set_region
from catalog.models import ProductVariant
from catalog.services import upsert_brand, upsert_category, upsert_product

from .charts import line_chart
from .delivery import DELIVERY_DAYS, estimate_delivery
from .models import DiscountCode, Order, OrderItem, OrderStatusEvent, Region
from .pricing import SHIPPING_FEES, calculate
from .seed_history import seed_history
from .selectors import dashboard, get_order, timeline
from .services import (
    InvalidTransition,
    OrderError,
    change_status,
    confirm_bank_transfer,
    place_order,
    record_past_order,
    record_vnpay_result,
    upsert_discount_code,
)


class OrderTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        upsert_product(
            slug="mouse",
            category=upsert_category(slug="chuot", name="Chuột"),
            brand=upsert_brand(slug="logitech", name="Logitech"),
            name="Chuột",
            description="",
            variants=[
                {"sku": "M1", "name": "Đen", "list_price": 200, "sale_price": 100, "on_hand": 8}
            ],
        )
        cls.variant = ProductVariant.objects.get(sku="M1")
        cls.order = Order.objects.create(
            code="TP0001", idempotency_key="k1", full_name="Nguyễn Văn A", phone="0900000000",
            email="a@example.com", address="Tuy Hòa", payment_method="cod",
            subtotal=200, discount=20, shipping_fee=30, total=210,
        )
        cls.item = OrderItem.objects.create(
            order=cls.order, variant=cls.variant, product_name="Chuột", variant_name="Đen",
            sku="M1", unit_price=100, quantity=2, line_total=200,
        )


class OrderConstraintTests(OrderTestCase):
    def assert_rejected(self, constraint, queryset, **values):
        with self.assertRaisesMessage(IntegrityError, constraint), transaction.atomic():
            queryset.update(**values)

    def test_database_rejects_inconsistent_amounts(self):
        orders, items = Order.objects.all(), OrderItem.objects.all()
        self.assert_rejected("order_total_matches", orders, total=211)
        self.assert_rejected("order_amounts_valid", orders, discount=201, total=29)
        self.assert_rejected("order_item_line_total_matches", items, line_total=199)
        self.assert_rejected("order_item_quantity_1_99", items, quantity=0, line_total=0)
        self.assert_rejected("order_item_quantity_1_99", items, quantity=100, line_total=10000)

    def test_idempotency_key_is_unique_per_email(self):
        self.order.pk, self.order.code = None, "TP0002"
        with self.assertRaisesMessage(IntegrityError, "order_email_idempotency_key_uniq"):
            self.order.save(force_insert=True)

    def test_percent_discount_cannot_exceed_100(self):
        with self.assertRaisesMessage(IntegrityError, "discount_value_valid"):
            DiscountCode.objects.create(code="X", kind="percent", value=101)


class ChangeStatusTests(OrderTestCase):
    def test_full_path_is_recorded(self):
        for status in ("confirmed", "shipping", "delivered"):
            change_status(order_id=self.order.pk, new_status=status)
        self.assertEqual(
            list(self.order.events.values_list("status", flat=True)),
            ["confirmed", "shipping", "delivered"],
        )
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.on_hand, 8)

    def test_cannot_skip_a_step(self):
        with self.assertRaises(InvalidTransition):
            change_status(order_id=self.order.pk, new_status="delivered")

    def test_cancelling_restocks_only_once(self):
        change_status(order_id=self.order.pk, new_status="cancelled")
        with self.assertRaises(InvalidTransition):
            change_status(order_id=self.order.pk, new_status="cancelled")
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.on_hand, 10)


class OrderAdminTests(OrderTestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("boss"))
        self.url = reverse("admin:orders_order_change", args=[self.order.pk])

    def post_status(self, status):
        prefixes = ("items", "events")
        management = {f"{p}-{k}_FORMS": 0 for p in prefixes for k in ("TOTAL", "INITIAL")}
        return self.client.post(self.url, {"status": status, **management})

    def test_pages_render(self):
        self.assertContains(self.client.get(reverse("admin:orders_order_changelist")), "TP0001")
        self.assertContains(self.client.get(self.url), "Chờ xác nhận")
        self.assertEqual(
            self.client.get(reverse("admin:orders_discountcode_changelist")).status_code, 200
        )

    def test_status_change_goes_through_the_service(self):
        self.assertEqual(self.post_status("confirmed").status_code, 302)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "confirmed")
        self.assertEqual(self.order.events.count(), 1)

    def test_invalid_status_is_a_form_error(self):
        self.assertEqual(self.post_status("delivered").status_code, 200)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "pending")


class PricingTests(SimpleTestCase):
    def quote(self, *lines, region="central", **code):
        discount = DiscountCode(code="X", **code) if code else None
        return calculate(lines, region=region, discount_code=discount)

    def test_subtotal_shipping_and_total(self):
        quote = self.quote((100000, 2), (50000, 1), region="north")
        self.assertEqual(
            (quote.subtotal, quote.discount, quote.shipping_fee, quote.total),
            (250000, 0, 40000, 290000),
        )

    def test_every_region_has_a_fee(self):
        self.assertEqual(set(SHIPPING_FEES), set(Region))

    def test_percent_discount_rounds_down_and_respects_the_cap(self):
        self.assertEqual(self.quote((999, 1), kind="percent", value=10).discount, 99)
        capped = self.quote((1000000, 1), kind="percent", value=10, max_discount=30000)
        self.assertEqual((capped.discount, capped.total), (30000, 995000))

    def test_fixed_discount_never_exceeds_the_subtotal(self):
        quote = self.quote((10000, 1), kind="fixed", value=50000)
        self.assertEqual((quote.discount, quote.total), (10000, 25000))

    def test_minimum_is_inclusive(self):
        code = {"kind": "fixed", "value": 1000, "min_subtotal": 50000}
        self.assertEqual(self.quote((50000, 1), **code).discount, 1000)
        below = self.quote((49999, 1), **code)
        self.assertEqual(below.discount, 0)
        self.assertIn("50.000đ", below.discount_error)

    def test_inactive_code_gives_nothing(self):
        quote = self.quote((50000, 1), kind="fixed", value=1000, is_active=False)
        self.assertEqual(quote.discount, 0)
        self.assertIn("hết hiệu lực", quote.discount_error)

    def test_empty_cart_costs_nothing(self):
        self.assertEqual(self.quote().total, 0)


CUSTOMER = {
    "full_name": "Nguyễn Văn A",
    "phone": "0912345678",
    "email": "a@example.com",
    "address": "1 Lê Lợi, Tuy Hòa",
    "payment_method": "cod",
}


def create_variants(**stock):
    upsert_product(
        slug="chuot",
        category=upsert_category(slug="chuot", name="Chuột"),
        brand=upsert_brand(slug="logitech", name="Logitech"),
        name="Chuột",
        description="",
        variants=[
            {"sku": sku, "name": sku, "list_price": 100000, "sale_price": 100000,
             "on_hand": on_hand}
            for sku, on_hand in stock.items()
        ],
    )


def on_hand(sku):
    return ProductVariant.objects.get(sku=sku).on_hand


def order_cart(cart, key=None, **changes):
    return place_order(
        cart_id=cart.pk, idempotency_key=key or uuid.uuid4(), **{**CUSTOMER, **changes}
    )


class PlaceOrderTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        create_variants(A=5, B=3)
        upsert_discount_code(code="GIAM10", kind="percent", value=10, min_subtotal=200000)

    def setUp(self):
        self.cart = add_item(cart_id=None, sku="A", quantity=2)

    def test_order_copies_the_cart_and_takes_stock(self):
        add_item(cart_id=self.cart.pk, sku="B", quantity=1)
        apply_discount(cart_id=self.cart.pk, code="GIAM10")
        set_region(cart_id=self.cart.pk, region="north")
        order = order_cart(self.cart, email="A@Example.com")
        self.assertEqual(
            (order.subtotal, order.discount, order.shipping_fee, order.total),
            (300000, 30000, 40000, 310000),
        )
        self.assertEqual((order.region, order.email), ("north", "a@example.com"))
        self.assertEqual(order.discount_code.code, "GIAM10")
        self.assertEqual((on_hand("A"), on_hand("B")), (3, 2))
        self.assertEqual([event.status for event in order.events.all()], ["pending"])
        self.cart.refresh_from_db()
        self.assertFalse(self.cart.items.exists())
        self.assertIsNone(self.cart.discount_code)

    def test_items_keep_the_price_and_name_at_purchase_time(self):
        order = order_cart(self.cart)
        ProductVariant.objects.filter(sku="A").update(sale_price=1, name="Đổi tên")
        item = order.items.get()
        self.assertEqual(
            (item.product_name, item.variant_name, item.unit_price, item.line_total),
            ("Chuột", "A", 100000, 200000),
        )

    def test_same_key_twice_makes_one_order(self):
        key = uuid.uuid4()
        first = order_cart(self.cart, key)
        add_item(cart_id=self.cart.pk, sku="A", quantity=1)
        second = order_cart(self.cart, key, email="A@EXAMPLE.COM")
        self.assertEqual(first, second)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(on_hand("A"), 3)

    def test_not_enough_stock_changes_nothing(self):
        add_item(cart_id=self.cart.pk, sku="B", quantity=3)
        ProductVariant.objects.filter(sku="B").update(on_hand=2)
        with self.assertRaisesMessage(OrderError, "Chỉ còn 2"):
            order_cart(self.cart)
        self.assertFalse(Order.objects.exists())
        self.assertEqual((on_hand("A"), on_hand("B")), (5, 2))
        self.assertEqual(self.cart.items.count(), 2)

    def test_unusable_discount_or_empty_cart_is_refused(self):
        apply_discount(cart_id=self.cart.pk, code="GIAM10")
        DiscountCode.objects.update(is_active=False)
        with self.assertRaisesMessage(OrderError, "hết hiệu lực"):
            order_cart(self.cart)
        self.cart.items.all().delete()
        with self.assertRaisesMessage(OrderError, "đang trống"):
            order_cart(self.cart)

    def test_cancelling_returns_the_stock(self):
        order = order_cart(self.cart)
        change_status(order_id=order.pk, new_status="cancelled")
        self.assertEqual(on_hand("A"), 5)

    def test_cod_order_is_paid_on_delivery(self):
        order = order_cart(self.cart)
        for status in ("confirmed", "shipping"):
            self.assertEqual(
                change_status(order_id=order.pk, new_status=status).payment_status, "unpaid"
            )
        order = change_status(order_id=order.pk, new_status="delivered")
        self.assertEqual(order.payment_status, "paid")


class VnpayTests(TestCase):
    def setUp(self):
        create_variants(A=5)
        cart = add_item(cart_id=None, sku="A", quantity=1)
        self.order = order_cart(cart, payment_method="vnpay")

    def pay(self, success):
        return record_vnpay_result(order_id=self.order.pk, success=success).payment_status

    def test_failed_payment_can_be_retried(self):
        self.assertEqual(self.pay(False), "failed")
        self.assertEqual(self.pay(True), "paid")

    def test_repeated_or_late_results_do_not_change_a_paid_order(self):
        self.assertEqual([self.pay(True), self.pay(True), self.pay(False)], ["paid"] * 3)

    def test_unpaid_order_can_only_be_cancelled(self):
        with self.assertRaises(InvalidTransition):
            change_status(order_id=self.order.pk, new_status="confirmed")
        change_status(order_id=self.order.pk, new_status="cancelled")
        with self.assertRaisesMessage(OrderError, "đã hủy"):
            self.pay(True)

    def test_paid_order_can_be_confirmed(self):
        self.pay(True)
        change_status(order_id=self.order.pk, new_status="confirmed")

    def test_cod_order_is_refused(self):
        Order.objects.update(payment_method="cod")
        with self.assertRaises(OrderError):
            self.pay(True)


class BankTransferTests(TestCase):
    def setUp(self):
        create_variants(A=5)
        self.order = order_cart(
            add_item(cart_id=None, sku="A", quantity=1), payment_method="bank"
        )

    def test_order_waits_for_the_money(self):
        with self.assertRaises(InvalidTransition):
            change_status(order_id=self.order.pk, new_status="confirmed")
        for _ in range(2):
            order = confirm_bank_transfer(order_id=self.order.pk)
            self.assertEqual(order.payment_status, "paid")
        change_status(order_id=self.order.pk, new_status="confirmed")

    def test_cancelled_or_other_orders_are_refused(self):
        change_status(order_id=self.order.pk, new_status="cancelled")
        cod = order_cart(add_item(cart_id=None, sku="A", quantity=1))
        for order in (self.order, cod):
            with self.assertRaises(OrderError):
                confirm_bank_transfer(order_id=order.pk)
            order.refresh_from_db()
            self.assertEqual(order.payment_status, "unpaid")

    def test_customer_cannot_pay_it_through_vnpay(self):
        with self.assertRaises(OrderError):
            record_vnpay_result(order_id=self.order.pk, success=True)

    def test_admin_action(self):
        cod = order_cart(add_item(cart_id=None, sku="A", quantity=1))
        self.client.force_login(get_user_model().objects.create_superuser("boss"))
        response = self.client.post(
            reverse("admin:orders_order_changelist"),
            {"action": "confirm_bank_transfer", "_selected_action": [self.order.pk, cod.pk]},
            follow=True,
        )
        self.assertContains(response, "Đã xác nhận tiền cho 1 đơn.")
        self.assertContains(response, f"{cod.code}: Đơn này không thanh toán bằng chuyển khoản.")
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, "paid")

    def test_page_shows_the_account_until_paid(self):
        track = reverse("orders:track")
        contact = {"code": self.order.code, "contact": CUSTOMER["phone"]}
        response = self.client.post(track, contact, follow=True)
        self.assertContains(response, "0000 0000 0000")
        self.assertNotContains(response, "Dự kiến giao")
        confirm_bank_transfer(order_id=self.order.pk)
        response = self.client.post(track, contact, follow=True)
        self.assertNotContains(response, "0000 0000 0000")
        self.assertContains(response, "Dự kiến giao")


class DeliveryTests(SimpleTestCase):
    def test_every_region_has_a_range(self):
        self.assertEqual(set(DELIVERY_DAYS), set(Region))
        self.assertEqual(
            estimate_delivery("north", date(2026, 12, 30)), (date(2027, 1, 2), date(2027, 1, 4))
        )


class ConcurrentOrderTests(TransactionTestCase):
    """Real threads with their own connections.

    The test holds a row lock until both orders are waiting in the database, so
    they always overlap instead of depending on lucky timing.
    """

    def run_together(self, locked_row, *calls):
        def run(call):
            try:
                return call()
            except OrderError as error:
                return error
            finally:
                connection.close()

        with ThreadPoolExecutor(len(calls)) as pool:
            with transaction.atomic():
                type(locked_row).objects.select_for_update().get(pk=locked_row.pk)
                futures = [pool.submit(run, call) for call in calls]
                self.wait_for_blocked(len(calls))
            return [future.result(timeout=10) for future in futures]

    def wait_for_blocked(self, count):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            with connection.cursor() as cursor:
                # The activity view is cached per transaction unless cleared.
                cursor.execute("SELECT pg_stat_clear_snapshot()")
                cursor.execute(
                    "SELECT count(*) FROM pg_stat_activity "
                    "WHERE datname = current_database() AND wait_event_type = 'Lock'"
                )
                if cursor.fetchone()[0] >= count:
                    return
            time.sleep(0.02)
        self.fail("The orders never waited for the lock.")

    def test_only_one_of_two_customers_gets_the_last_item(self):
        create_variants(LAST=1)
        carts = [add_item(cart_id=None, sku="LAST", quantity=1) for _ in range(2)]
        results = self.run_together(
            ProductVariant.objects.get(sku="LAST"),
            lambda: order_cart(carts[0], email="a@example.com"),
            lambda: order_cart(carts[1], email="b@example.com"),
        )
        self.assertEqual(sorted(type(r).__name__ for r in results), ["Order", "OrderError"])
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(on_hand("LAST"), 0)

    def test_double_click_makes_one_order(self):
        create_variants(A=5)
        cart = add_item(cart_id=None, sku="A", quantity=1)
        key = uuid.uuid4()
        first, second = self.run_together(
            Cart.objects.get(pk=cart.pk),
            lambda: order_cart(cart, key),
            lambda: order_cart(cart, key),
        )
        self.assertEqual(first, second)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(on_hand("A"), 4)

    def test_same_key_from_two_carts_makes_one_order(self):
        create_variants(A=5)
        carts = [add_item(cart_id=None, sku="A", quantity=1) for _ in range(2)]
        key = uuid.uuid4()
        first, second = self.run_together(
            ProductVariant.objects.get(sku="A"),
            lambda: order_cart(carts[0], key),
            lambda: order_cart(carts[1], key),
        )
        self.assertEqual(first, second)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(on_hand("A"), 4)


class CheckoutPageTests(TestCase):
    def setUp(self):
        create_variants(A=5)
        self.client.post(reverse("cart:add"), {"sku": "A", "quantity": 2})
        self.url = reverse("orders:checkout")

    def submit(self, **changes):
        key = self.client.get(self.url).context["form"]["idempotency_key"].value()
        return self.client.post(self.url, {**CUSTOMER, "idempotency_key": key, **changes})

    def test_cod_flow(self):
        self.assertContains(self.client.get(reverse("cart:detail")), "Tiến hành thanh toán")
        response = self.submit(phone="+84 912.345.678")
        order = Order.objects.get()
        self.assertRedirects(response, reverse("orders:detail", args=[order.code]))
        self.assertEqual(order.phone, "0912345678")
        page = self.client.get(response.url)
        self.assertContains(page, order.code)
        self.assertContains(page, "225.000đ")

    def test_resubmitting_the_same_page_shows_the_same_order(self):
        key = str(uuid.uuid4())
        first = self.submit(idempotency_key=key)
        second = self.client.post(self.url, {**CUSTOMER, "idempotency_key": key})
        self.assertEqual(first.url, second.url)
        self.assertEqual(Order.objects.count(), 1)

    def test_vnpay_flow_with_failure_then_success(self):
        response = self.submit(payment_method="vnpay")
        order = Order.objects.get()
        gateway = reverse("orders:vnpay", args=[order.code])
        self.assertRedirects(response, gateway)
        page = self.client.post(gateway, {"result": "failure"}, follow=True)
        self.assertContains(page, "Thanh toán thất bại")
        self.assertEqual(self.client.post(gateway, {"result": "x"}).status_code, 200)
        for result in ("success", "success", "failure"):
            page = self.client.post(gateway, {"result": result}, follow=True)
            self.assertContains(page, "Đã thanh toán")
        self.assertRedirects(
            self.client.get(gateway), reverse("orders:detail", args=[order.code])
        )

    def test_invalid_form_keeps_input_and_key(self):
        key = str(uuid.uuid4())
        response = self.submit(phone="123", email="sai", address=" ", idempotency_key=key)
        for text in ("Số điện thoại không hợp lệ", "Email không hợp lệ", "Hãy nhập địa chỉ"):
            self.assertContains(response, text)
        self.assertContains(response, key)
        self.assertContains(response, "Nguyễn Văn A")
        self.assertFalse(Order.objects.exists())

    def test_broken_key_restarts_checkout(self):
        self.assertRedirects(self.submit(idempotency_key="x"), self.url)

    def test_stock_lost_during_checkout_sends_back_to_the_cart(self):
        key = str(uuid.uuid4())
        ProductVariant.objects.update(on_hand=1)
        response = self.client.post(
            self.url, {**CUSTOMER, "idempotency_key": key}, follow=True
        )
        self.assertRedirects(response, reverse("cart:detail"))
        self.assertContains(response, "Chỉ còn 1")
        self.assertNotContains(response, "Tiến hành thanh toán")
        self.assertRedirects(self.client.get(self.url), reverse("cart:detail"))

    def test_empty_cart_cannot_check_out(self):
        self.assertRedirects(self.client_class().get(self.url), reverse("cart:detail"))

    def test_order_pages_are_private_to_the_buyer(self):
        self.submit()
        code = Order.objects.get().code
        stranger = self.client_class()
        for name in ("detail", "vnpay"):
            url = reverse(f"orders:{name}", args=[code])
            self.assertEqual(stranger.get(url).status_code, 404)


class TrackOrderTests(OrderTestCase):
    def setUp(self):
        self.url = reverse("orders:track")

    def track(self, code="TP0001", contact="0900000000"):
        return self.client.post(self.url, {"code": code, "contact": contact}, follow=True)

    def test_finds_the_order_by_phone_or_email(self):
        for contact in ("0900000000", "+84 900 000 000", "A@Example.com"):
            self.client = self.client_class()
            response = self.track(" tp0001 ", contact)
            self.assertRedirects(response, reverse("orders:detail", args=["TP0001"]))
            self.assertContains(response, "Tiến trình đơn hàng")

    def test_wrong_code_and_wrong_contact_give_the_same_answer(self):
        for code, contact in (("TP9999", "0900000000"), ("TP0001", "0911111111")):
            response = self.track(code, contact)
            self.assertContains(response, "Không tìm thấy đơn hàng khớp")
        url = reverse("orders:detail", args=["TP0001"])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_invalid_input_shows_errors(self):
        self.assertContains(self.track("", "abc"), "Hãy nhập mã đơn hàng")
        self.assertContains(self.track("TP0001", "abc"), "không hợp lệ")
        self.assertEqual(self.track("\x00", "\x00").status_code, 200)

    def test_timeline_shows_done_and_remaining_steps(self):
        self.order.events.create(status="pending")
        change_status(order_id=self.order.pk, new_status="confirmed")
        steps = timeline(get_order("TP0001"))
        self.assertEqual(
            [(label, time is not None) for label, time in steps],
            [("Chờ xác nhận", True), ("Đã xác nhận", True), ("Đang giao", False),
             ("Đã giao", False)],
        )

    def test_timeline_of_a_cancelled_order_ends_there(self):
        self.order.events.create(status="pending")
        change_status(order_id=self.order.pk, new_status="cancelled")
        labels = [label for label, _ in timeline(get_order("TP0001"))]
        self.assertEqual(labels, ["Chờ xác nhận", "Đã hủy"])


class DashboardTests(TestCase):
    TODAY = date(2026, 12, 28)

    @classmethod
    def setUpTestData(cls):
        create_variants(A=5, B=5)
        cls.variants = {v.sku: v for v in ProductVariant.objects.select_related("product")}

    def add(self, age, *, paid=True, status="delivered", email="a@example.com", quantity=1, hour=12):
        placed_at = timezone.make_aware(
            datetime.combine(self.TODAY - timedelta(days=age), clock(hour))
        )
        number = Order.objects.count() + 1
        record_past_order(
            code=f"T{number}", lines=[(self.variants["A"], quantity)],
            events=[(status, placed_at)], paid=paid, region="central",
            **{**CUSTOMER, "email": email},
        )

    def tiles(self):
        return {t["label"]: (t["value"], t["change"]) for t in dashboard(self.TODAY)["tiles"]}

    def test_compares_seven_days_with_the_seven_before(self):
        self.add(0)
        self.add(6, email="b@example.com")
        self.add(6, email="b@example.com")
        self.add(7)
        self.add(13)
        self.add(14)  # outside both periods
        self.assertEqual(
            self.tiles(),
            {"Doanh thu": (375000, 50), "Đơn hàng": (3, 50), "Khách hàng": (2, 100)},
        )

    def test_unpaid_orders_bring_no_revenue_and_cancelled_ones_never_count(self):
        self.add(0, paid=False)
        self.add(0, status="cancelled")
        self.assertEqual(
            self.tiles(),
            {"Doanh thu": (0, None), "Đơn hàng": (1, None), "Khách hàng": (1, None)},
        )

    def test_chart_groups_by_local_day(self):
        # 00:30 and 23:30 in Vietnam are different days in UTC.
        self.add(1, hour=0)
        self.add(1, hour=23)
        marks = dashboard(self.TODAY)["chart"]["marks"]
        self.assertEqual([mark["amount"] for mark in marks], [0, 0, 0, 0, 0, 250000, 0])
        self.assertEqual(marks[-1]["date"], self.TODAY)

    def test_category_shares(self):
        self.add(0, quantity=3)
        (row,) = dashboard(self.TODAY)["categories"]
        self.assertEqual((row["name"], row["units"], row["percent"]), ("Chuột", 3, 100))

    def test_tick_steps_cover_the_highest_value(self):
        for highest in (0, 1, 400000, 400001, 7_200_000, 55_000_000, 987_654_321):
            chart = line_chart([(self.TODAY, highest)])
            self.assertGreaterEqual(chart["marks"][0]["y"], 16)
            self.assertEqual(len({tick["label"] for tick in chart["ticks"]}), 5)

    def test_admin_home_renders_with_and_without_orders(self):
        self.client.force_login(get_user_model().objects.create_superuser("boss"))
        self.assertContains(self.client.get(reverse("admin:index")), "Chưa có đơn hàng nào")
        with patch("django.utils.timezone.localdate", return_value=self.TODAY):
            self.add(0, quantity=2)
            response = self.client.get(reverse("admin:index"))
        self.assertContains(response, "Doanh thu 7 ngày gần nhất")
        self.assertContains(response, "225.000đ")

    def test_staff_without_permission_see_no_figures(self):
        user = get_user_model().objects.create_user("staff", is_staff=True)
        self.client.force_login(user)
        self.assertNotContains(self.client.get(reverse("admin:index")), "Doanh thu")


class SeedHistoryTests(TestCase):
    def test_adds_each_day_once_and_leaves_stock_alone(self):
        with self.settings(DEBUG=True):
            call_command("seed_demo", stdout=StringIO())
        count = Order.objects.count()
        now = timezone.localtime()
        self.assertGreaterEqual(count, 14 * 3)
        self.assertEqual(on_hand("KB-G413-CB"), 18)
        self.assertFalse(OrderStatusEvent.objects.filter(created_at__gt=now).exists())
        self.assertEqual(seed_history(now), 0)
        self.assertGreater(seed_history(now + timedelta(days=1)), 0)
