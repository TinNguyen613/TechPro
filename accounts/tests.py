import uuid

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from cart.services import add_item
from orders.models import Order
from orders.services import change_status
from orders.tests import CUSTOMER, create_variants, order_cart

from .services import AccountError, register_customer

PASSWORD = "mat-khau-thu-9"


def register(email="a@example.com", name="Nguyễn Văn A"):
    return register_customer(full_name=name, email=email, password=PASSWORD)


class RegisterTests(TestCase):
    url = reverse("accounts:register")

    def submit(self, **changes):
        data = {"full_name": "Trần Thị B", "email": "B@Example.com", "password": PASSWORD,
                "password_again": PASSWORD}
        return self.client.post(self.url, {**data, **changes}, follow=True)

    def test_registering_logs_in_and_keeps_the_cart(self):
        create_variants(A=5)
        self.client.post(reverse("cart:add"), {"sku": "A", "quantity": 2})
        response = self.submit()
        self.assertContains(response, "Bạn chưa có đơn hàng nào")
        self.assertEqual(response.context["cart_count"], 2)
        user = get_user_model().objects.get()
        self.assertEqual((user.username, user.get_full_name()), ("b@example.com", "Trần Thị B"))
        self.assertFalse(user.is_staff)
        self.assertTrue(user.check_password(PASSWORD))

    def test_mistakes_create_nothing(self):
        register()
        for changes in (
            {"email": "A@example.com"},
            {"email": "sai"},
            {"password_again": "khac"},
            {"password": "ngan", "password_again": "ngan"},
            {"full_name": " "},
        ):
            response = self.submit(**changes)
            self.assertTrue(response.context["form"].errors, changes)
        self.assertEqual(get_user_model().objects.count(), 1)

    def test_email_is_unique_whatever_its_case(self):
        register()
        with self.assertRaises(AccountError):
            register(email="A@EXAMPLE.COM")

    def test_next_never_leaves_the_site(self):
        response = self.submit(next="https://evil.example/")
        self.assertEqual(response.redirect_chain[0][0], reverse("accounts:orders"))


class LoginTests(TestCase):
    def setUp(self):
        self.user = register()

    def login(self, **changes):
        data = {"username": "A@Example.com", "password": PASSWORD, **changes}
        return self.client.post(reverse("accounts:login"), data)

    def test_login_ignores_case_and_goes_back(self):
        self.assertRedirects(
            self.login(next=reverse("catalog:product_list")), reverse("catalog:product_list")
        )

    def test_wrong_password(self):
        self.assertContains(self.login(password="sai"), "Email hoặc mật khẩu không đúng.")

    def test_logout_forgets_orders_opened_in_this_browser(self):
        create_variants(A=5)
        order = order_cart(add_item(cart_id=None, sku="A", quantity=1), user=self.user)
        url = reverse("orders:detail", args=[order.code])
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.post(reverse("accounts:logout"))
        self.assertEqual(self.client.get(url).status_code, 404)


class OrderHistoryTests(TestCase):
    def setUp(self):
        create_variants(A=20)
        self.user = register()
        self.url = reverse("accounts:orders")

    def place(self, **changes):
        return order_cart(add_item(cart_id=None, sku="A", quantity=1), **changes)

    def test_login_is_required(self):
        self.assertRedirects(
            self.client.get(self.url), f"{reverse('accounts:login')}?next={self.url}"
        )

    def test_shows_only_own_orders(self):
        mine = self.place(user=self.user)
        theirs = self.place(user=register(email="b@example.com"))
        # Same email but bought without an account: the email was never verified.
        guest = self.place()
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertContains(response, mine.code)
        for order in (theirs, guest):
            self.assertNotContains(response, order.code)
            for page in ("detail", "invoice", "vnpay"):
                url = reverse(f"orders:{page}", args=[order.code])
                self.assertEqual(self.client.get(url).status_code, 404, url)

    def test_checkout_links_the_order_and_fills_in_the_next_one(self):
        self.client.force_login(self.user)
        self.client.post(reverse("cart:add"), {"sku": "A", "quantity": 1})
        checkout = reverse("orders:checkout")
        self.assertContains(self.client.get(checkout), "a@example.com")
        self.client.post(checkout, {**CUSTOMER, "idempotency_key": uuid.uuid4()})
        self.assertEqual(Order.objects.get().user, self.user)
        self.client.post(reverse("cart:add"), {"sku": "A", "quantity": 1})
        self.assertContains(self.client.get(checkout), CUSTOMER["address"])

    def test_number_of_queries_does_not_grow(self):
        self.client.force_login(self.user)
        self.place(user=self.user)
        self.client.get(self.url)
        with self.assertNumQueries(7) as one:
            self.client.get(self.url)
        for _ in range(4):
            self.place(user=self.user)
        with self.assertNumQueries(len(one.captured_queries)):
            self.client.get(self.url)

    def test_invoice(self):
        order = self.place(user=self.user)
        url = reverse("orders:invoice", args=[order.code])
        self.client.force_login(self.user)
        response = self.client.get(url)
        self.assertContains(response, "HÓA ĐƠN BÁN HÀNG")
        self.assertContains(response, "125.000đ")
        change_status(order_id=order.pk, new_status="cancelled")
        self.assertRedirects(self.client.get(url), reverse("orders:detail", args=[order.code]))
