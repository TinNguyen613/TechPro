from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from catalog.models import Product, ProductVariant
from catalog.services import upsert_brand, upsert_category, upsert_product
from orders.services import upsert_discount_code

from . import selectors, services
from .models import Cart, CartItem


class CartTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        upsert_product(
            slug="chuot",
            category=upsert_category(slug="chuot", name="Chuột"),
            brand=upsert_brand(slug="logitech", name="Logitech"),
            name="Chuột",
            description="",
            variants=[
                {"sku": "A", "name": "Đen", "list_price": 150000, "sale_price": 100000,
                 "on_hand": 5},
                {"sku": "B", "name": "Trắng", "list_price": 150000, "sale_price": 120000,
                 "on_hand": 500},
                {"sku": "SOLD", "name": "Xanh", "list_price": 1, "sale_price": 1, "on_hand": 0},
            ],
        )
        upsert_discount_code(code="GIAM10", kind="percent", value=10, min_subtotal=200000)
        upsert_discount_code(code="CU", kind="fixed", value=1000, is_active=False)

    def add(self, sku="A", quantity=1, cart_id=None):
        return services.add_item(cart_id=cart_id, sku=sku, quantity=quantity)


class CartServiceTests(CartTestCase):
    def test_adding_twice_merges_into_one_line(self):
        cart = self.add(quantity=2)
        self.assertEqual(self.add(quantity=3, cart_id=cart.pk), cart)
        self.assertEqual(cart.items.get().quantity, 5)

    def test_cannot_add_more_than_stock_across_several_adds(self):
        cart = self.add(quantity=4)
        with self.assertRaisesMessage(services.CartError, "Chỉ còn 5 sản phẩm"):
            self.add(quantity=2, cart_id=cart.pk)
        self.assertEqual(cart.items.get().quantity, 4)

    def test_reserved_stock_is_not_available(self):
        ProductVariant.objects.filter(sku="A").update(reserved=3)
        with self.assertRaisesMessage(services.CartError, "Chỉ còn 2 sản phẩm"):
            self.add(quantity=3)

    def test_quantity_is_capped_at_99(self):
        cart = self.add("B", 99)
        with self.assertRaisesMessage(services.CartError, "tối đa 99"):
            self.add("B", 1, cart.pk)

    def test_sold_out_hidden_and_unknown_products_are_refused(self):
        with self.assertRaisesMessage(services.CartError, "hết hàng"):
            self.add("SOLD")
        with self.assertRaisesMessage(services.CartError, "không tồn tại"):
            self.add("KHONG-CO")
        Product.objects.update(is_active=False)
        with self.assertRaisesMessage(services.CartError, "ngừng bán"):
            self.add("A")
        self.assertFalse(Cart.objects.exists())

    def test_set_quantity_checks_stock(self):
        cart = self.add()
        item = cart.items.get()
        services.set_quantity(cart_id=cart.pk, item_id=item.pk, quantity=5)
        with self.assertRaises(services.CartError):
            services.set_quantity(cart_id=cart.pk, item_id=item.pk, quantity=6)
        item.refresh_from_db()
        self.assertEqual(item.quantity, 5)

    def test_cannot_touch_another_cart(self):
        mine, other = self.add(), self.add()
        item = other.items.get()
        with self.assertRaises(services.CartError):
            services.remove_item(cart_id=mine.pk, item_id=item.pk)
        with self.assertRaises(services.CartError):
            services.set_quantity(cart_id=mine.pk, item_id=item.pk, quantity=2)

    def test_database_enforces_quantity_range(self):
        cart = self.add()
        for quantity in (0, 100):
            with (
                self.assertRaisesMessage(IntegrityError, "cart_item_quantity_1_99"),
                transaction.atomic(),
            ):
                CartItem.objects.filter(cart=cart).update(quantity=quantity)

    def test_discount_code_ignores_case_and_must_be_usable(self):
        cart = self.add(quantity=1)
        for code, message in (
            ("sai", "không tồn tại"), ("CU", "hết hiệu lực"), ("GIAM10", "đơn từ 200.000đ"),
        ):
            with self.assertRaisesMessage(services.CartError, message):
                services.apply_discount(cart_id=cart.pk, code=code)
        self.add(quantity=1, cart_id=cart.pk)
        services.apply_discount(cart_id=cart.pk, code="giam10")
        self.assertEqual(selectors.get_summary(cart.pk).quote.discount, 20000)

    def test_summary_reacts_to_price_stock_and_minimum_changes(self):
        cart = self.add(quantity=3)
        services.apply_discount(cart_id=cart.pk, code="GIAM10")
        services.set_region(cart_id=cart.pk, region="south")
        ProductVariant.objects.filter(sku="A").update(on_hand=1, sale_price=50000)
        summary = selectors.get_summary(cart.pk)
        self.assertIn("Chỉ còn 1", summary.lines[0].problem)
        self.assertTrue(summary.has_problem)
        self.assertEqual((summary.quote.subtotal, summary.quote.discount), (150000, 0))
        self.assertIn("đơn từ", summary.quote.discount_error)
        self.assertEqual(summary.quote.total, 185000)


class CartPageTests(CartTestCase):
    def setUp(self):
        self.url = reverse("cart:detail")

    def post(self, name, data=None, *args):
        return self.client.post(reverse(f"cart:{name}", args=args), data, follow=True)

    def test_empty_cart(self):
        self.assertContains(self.client.get(self.url), "Giỏ hàng đang trống")

    def test_whole_flow(self):
        response = self.post("add", {"sku": "A", "quantity": 2})
        self.assertRedirects(response, self.url)
        self.assertEqual(int(str(response.context["cart_count"])), 2)
        self.assertContains(response, "225.000đ")
        item = CartItem.objects.get()
        self.assertContains(self.post("update", {"quantity": 3}, item.pk), "325.000đ")
        self.assertContains(self.post("apply_discount", {"code": "giam10"}), "295.000đ")
        self.assertContains(self.post("set_region", {"region": "north"}), "310.000đ")
        self.assertContains(self.post("remove_discount"), "340.000đ")
        self.assertContains(self.post("remove", None, item.pk), "Giỏ hàng đang trống")

    def test_bad_input_shows_a_message(self):
        self.post("add", {"sku": "A", "quantity": 1})
        item = CartItem.objects.get()
        for quantity, message in (
            ("0", "tối thiểu là 1"), ("100", "tối đa 99"), ("abc", "số nguyên"),
            ("", "Hãy nhập số lượng"), ("6", "Chỉ còn 5"),
        ):
            self.assertContains(self.post("update", {"quantity": quantity}, item.pk), message)
        self.assertContains(self.post("set_region", {"region": "x"}), "Khu vực không hợp lệ")
        self.assertContains(self.post("apply_discount", {"code": ""}), "Hãy nhập mã")
        item.refresh_from_db()
        self.assertEqual(item.quantity, 1)

    def test_failed_add_returns_to_the_product_but_never_off_site(self):
        product = reverse("catalog:product_detail", args=["chuot"])
        data = {"sku": "A", "quantity": 9, "next": product}
        response = self.post("add", data)
        self.assertRedirects(response, product)
        self.assertContains(response, "Chỉ còn 5")
        response = self.post("add", {**data, "next": "https://evil.example/"})
        self.assertRedirects(response, self.url)

    def test_visitors_do_not_share_carts(self):
        self.post("add", {"sku": "A", "quantity": 1})
        self.assertContains(self.client_class().get(self.url), "Giỏ hàng đang trống")

    def test_cart_deleted_on_the_server_is_treated_as_empty(self):
        self.post("add", {"sku": "A", "quantity": 1})
        Cart.objects.all().delete()
        self.assertContains(self.client.get(self.url), "Giỏ hàng đang trống")
        self.assertContains(self.post("remove_discount"), "Giỏ hàng đang trống")
        self.assertContains(self.post("add", {"sku": "A", "quantity": 1}), "Đã thêm")

    def test_changes_require_post(self):
        self.assertEqual(self.client.get(reverse("cart:add")).status_code, 405)

    def test_product_page_hides_the_button_when_sold_out(self):
        url = reverse("catalog:product_detail", args=["chuot"])
        self.assertContains(self.client.get(url, {"v": "A"}), "Thêm vào giỏ hàng")
        self.assertNotContains(self.client.get(url, {"v": "SOLD"}), "Thêm vào giỏ hàng")
