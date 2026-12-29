from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from catalog.models import ProductVariant
from orders.models import Order
from orders.tests import create_variants, order_cart
from cart.services import add_item

from .fields import NumberField
from .markup import default_markup, price_with_vat, selling_price
from .models import PricingConfiguration, VariantCost
from .seed_costs import seed_costs
from .selectors import price_table
from .services import PricingError, publish_prices, save_price_table


def row(cost, markup=None, vat=10, quantity=1):
    return {"cost_price": Decimal(cost), "markup_percent": markup, "vat_rate": vat,
            "quantity": quantity}


class MarkupTests(SimpleTestCase):
    def test_examples_and_limits(self):
        rules = PricingConfiguration()
        for cost, markup, price in (
            (500_000, 20, 600_000),
            (999_999, 20, 1_199_999),
            (1_000_000, 22, 1_220_000),
            (2_000_000, 22, 2_440_000),
            (5_000_000, 22, 6_100_000),
            (5_000_001, 25, 6_250_001),
            (10_000_000, 25, 12_500_000),
        ):
            with self.subTest(cost=cost):
                self.assertEqual(default_markup(Decimal(cost), rules), markup)
                self.assertEqual(selling_price(cost, markup), price)

    def test_half_a_dong_rounds_up(self):
        self.assertEqual(selling_price(5, 10), 6)
        self.assertEqual(price_with_vat(5, 10), 6)
        self.assertEqual(selling_price(1_000_000, Decimal("22.75")), 1_227_500)

    def test_vietnamese_numbers(self):
        money = NumberField(lowest=0, highest=10**9)
        self.assertEqual(money.clean("1.234.567 đ"), 1_234_567)
        percent = NumberField(lowest=0, highest=100, places=2, grouped=False)
        self.assertEqual(percent.clean("22,5%"), Decimal("22.5"))
        for field, text in ((money, "1,5"), (money, "NaN"), (money, "1e5"), (money, "-1"),
                            (percent, "101"), (percent, "1,234")):
            with self.subTest(text=text), self.assertRaises(Exception):
                field.clean(text)


class PriceTableTests(TestCase):
    def setUp(self):
        create_variants(A=5, B=5)
        self.a = ProductVariant.objects.get(sku="A")
        self.b = ProductVariant.objects.get(sku="B")
        self.admin = get_user_model().objects.create_superuser("boss")
        self.url = reverse("pricing:table")

    def post(self, *rows, **extra):
        data = {f"row_{name}": [item.get(name, "") for item in rows]
                for name in ("variant", "cost_price", "markup_percent", "vat_rate", "quantity")}
        return self.client.post(self.url, {**data, **extra}, follow=True)

    def test_save_edit_and_remove(self):
        self.client.force_login(self.admin)
        self.post(
            {"variant": self.a.pk, "cost_price": "2.000.000", "vat_rate": "8", "quantity": "3"},
            {"variant": self.b.pk, "cost_price": "500.000", "markup_percent": "30,5",
             "vat_rate": "10", "quantity": "1"},
        )
        rows = {item.variant_id: item for item in price_table()}
        self.assertEqual((rows[self.a.pk].price, rows[self.a.pk].amount), (2_440_000, 7_320_000))
        self.assertEqual(rows[self.b.pk].price, 652_500)

        self.post({"variant": self.a.pk, "cost_price": "2.000.000", "markup_percent": "25",
                   "quantity": "3"})
        self.assertEqual([(item.variant_id, item.price) for item in price_table()],
                         [(self.a.pk, 2_500_000)])
        self.assertFalse(VariantCost.objects.get(variant=self.b).is_active)
        self.assertContains(self.client.get(self.url), "2.000.000")

    def test_mistakes_save_nothing_and_keep_the_input(self):
        self.client.force_login(self.admin)
        good = {"variant": self.a.pk, "cost_price": "100", "quantity": "1"}
        for change in ({"cost_price": "0"}, {"cost_price": "abc"}, {"markup_percent": "501"},
                       {"vat_rate": "101"}, {"quantity": "0"}):
            with self.subTest(change=change):
                response = self.post({**good, "variant": self.b.pk}, {**good, **change})
                self.assertContains(response, "Chưa lưu")
                self.assertContains(response, next(iter(change.values())))
        self.assertFalse(VariantCost.objects.exists())

    def test_only_admins_see_costs(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        staff = get_user_model().objects.create_user("staff", is_staff=True)
        staff.user_permissions.add(Permission.objects.get(codename="view_invoice"))
        self.client.force_login(staff)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url).status_code, 403)

    def test_publishing_adds_vat_and_respects_the_list_price(self):
        self.client.force_login(self.admin)
        old_price = self.b.sale_price
        rows = [{"variant": variant.pk, "cost_price": "2.000.000", "vat_rate": "10",
                 "quantity": "1"} for variant in (self.a, self.b)]
        self.post(*rows, publish="1", selected=[self.a.pk])
        self.a.refresh_from_db()
        self.b.refresh_from_db()
        self.assertEqual((self.a.sale_price, self.a.list_price), (2_684_000, 2_684_000))
        self.assertEqual(self.b.sale_price, old_price)

    def test_publishing_without_a_vat_rate_changes_nothing(self):
        save_price_table(
            rows={self.a.pk: row(100_000), self.b.pk: row(100_000, vat=None)}, user=self.admin
        )
        with self.assertRaises(PricingError):
            publish_prices(variant_ids=[self.a.pk, self.b.pk], user=self.admin)
        self.a.refresh_from_db()
        self.assertNotEqual(self.a.sale_price, 132_000)

    def test_an_order_keeps_the_cost_of_its_day(self):
        save_price_table(rows={self.a.pk: row(100_000)}, user=self.admin)
        order_cart(add_item(cart_id=None, sku="A", quantity=1))
        order_cart(add_item(cart_id=None, sku="B", quantity=1))
        save_price_table(rows={self.a.pk: row(900_000, 25)}, user=self.admin)
        items = {item.sku: item for order in Order.objects.all() for item in order.items.all()}
        self.assertEqual((items["A"].cost_price, items["A"].markup_percent), (100_000, 20))
        self.assertIsNone(items["B"].cost_price)

    def test_demo_costs_never_replace_real_ones(self):
        save_price_table(rows={self.a.pk: row(123_000)}, user=self.admin)
        self.assertEqual(seed_costs(), 1)
        self.assertEqual(seed_costs(), 0)
        self.assertEqual(VariantCost.objects.get(variant=self.a).cost_price, 123_000)

    def test_configuration_page(self):
        self.client.force_login(self.admin)
        url = reverse("admin:pricing_pricingconfiguration_add")
        data = {"low_limit": "1000000", "high_limit": "5000000", "low_markup": "21",
                "middle_markup": "22", "high_markup": "25", "shipping_vat_rate": ""}
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertEqual(PricingConfiguration.objects.get().low_markup, 21)
        self.assertEqual(self.client.get(url).status_code, 403)
        change = reverse("admin:pricing_pricingconfiguration_change", args=[1])
        response = self.client.post(change, {**data, "low_limit": "6000000"})
        self.assertContains(response, "Mốc thứ nhất phải")
