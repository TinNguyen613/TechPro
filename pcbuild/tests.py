from io import StringIO

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from cart.models import Cart, CartItem
from catalog.models import ProductVariant

from .compatibility import ERROR, OK, WAITING, check_build, required_watts
from .sample_builds import SAMPLE_BUILDS
from .selectors import SLOTS, get_build
from .services import BuildError, add_build_to_cart

GOOD, BAD = (skus for _, skus in SAMPLE_BUILDS)
SOCKET, RAM, POWER, FORM_FACTOR, GPU_LENGTH = range(5)


class CompatibilityTests(SimpleTestCase):
    def statuses(self, **changes):
        specs = {
            "cpu": {"socket": "AM5", "tdp_w": 100},
            "mainboard": {"socket": "AM5", "ram_type": "DDR5", "form_factor": "ATX"},
            "ram": {"ram_type": "DDR5"},
            "ssd": {},
            "gpu": {"tdp_w": 200, "length_mm": 300},
            "psu": {"wattage_w": 490},
            "case": {"supported_form_factors": ["ATX"], "max_gpu_length_mm": 300},
        }
        for slot, values in changes.items():
            specs[slot] = {**specs[slot], **values}
        return [check.status for check in check_build(specs)]

    def assert_only_error(self, index, **changes):
        expected = [OK] * 5
        expected[index] = ERROR
        self.assertEqual(self.statuses(**changes), expected)

    def test_limits_are_inclusive(self):
        # 490 W needed and supplied; a 300 mm card in a 300 mm case.
        self.assertEqual(self.statuses(), [OK] * 5)

    def test_each_rule_fails_on_its_own(self):
        self.assert_only_error(SOCKET, cpu={"socket": "AM4"})
        self.assert_only_error(RAM, ram={"ram_type": "DDR4"})
        self.assert_only_error(POWER, psu={"wattage_w": 489})
        self.assert_only_error(FORM_FACTOR, case={"supported_form_factors": ["Mini-ITX"]})
        self.assert_only_error(GPU_LENGTH, gpu={"length_mm": 301})

    def test_required_power_rounds_up(self):
        self.assertEqual(required_watts(65, 115), 334)
        self.assertEqual(required_watts(65, 450), 770)  # 769.5

    def test_missing_or_malformed_specs_are_not_called_compatible(self):
        self.assert_only_error(SOCKET, cpu={"socket": None})
        self.assert_only_error(POWER, psu={"wattage_w": "650W"})
        self.assert_only_error(FORM_FACTOR, case={"supported_form_factors": "ATX"})

    def test_rules_wait_until_their_parts_are_chosen(self):
        checks = check_build({"cpu": {"socket": "AM5"}, "mainboard": {"socket": "AM5"}})
        self.assertEqual([check.status for check in checks], [OK] + [WAITING] * 4)


class BuilderTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        with override_settings(DEBUG=True):
            call_command("seed_demo", stdout=StringIO())

    def setUp(self):
        self.url = reverse("pcbuild:builder")

    def test_sample_builds_exist_in_the_seed_data(self):
        good, bad = get_build(GOOD), get_build(BAD)
        self.assertTrue(good.is_complete and bad.is_complete)
        self.assertEqual([check.status for check in good.checks], [OK] * 5)
        self.assertEqual([check.status for check in bad.checks], [ERROR] * 5)
        self.assertTrue(good.can_add)
        self.assertFalse(bad.can_add)
        self.assertEqual(good.total, sum(part.sale_price for part in good.parts))

    def test_every_slot_has_choices(self):
        self.assertEqual([slot.name for slot in get_build({}).slots], list(SLOTS))
        self.assertTrue(all(slot.options for slot in get_build({}).slots))

    def test_page_explains_each_error(self):
        response = self.client.get(self.url, BAD)
        for text in (
            "Có 5 lỗi tương thích",
            "CPU dùng socket AM5 nhưng mainboard là LGA1700",
            "RAM là DDR5 nhưng mainboard chỉ hỗ trợ DDR4",
            "Nguồn 650 W không đủ, cần tối thiểu 770 W",
            "Mainboard cỡ Micro-ATX nhưng case chỉ hỗ trợ Mini-ITX",
            "Card dài 340 mm vượt giới hạn 330 mm",
        ):
            self.assertContains(response, text)

    def test_page_ignores_unknown_and_misplaced_parts(self):
        params = {"cpu": "khong-co", "ram": GOOD["cpu"], "gpu": "\x00", "x": "1"}
        response = self.client.get(self.url, params)
        self.assertContains(response, "Đã chọn 0/7 linh kiện")

    def test_adding_a_build_puts_all_parts_in_the_cart(self):
        response = self.client.post(reverse("pcbuild:add_to_cart"), GOOD, follow=True)
        self.assertRedirects(response, reverse("cart:detail"))
        items = CartItem.objects.select_related("variant")
        self.assertEqual({item.variant.sku: item.quantity for item in items},
                         {sku: 1 for sku in GOOD.values()})
        self.assertEqual(Cart.objects.count(), 1)

    def test_incompatible_or_incomplete_build_is_refused_by_the_server(self):
        url = reverse("pcbuild:add_to_cart")
        response = self.client.post(url, BAD, follow=True)
        self.assertContains(response, "còn lỗi tương thích nên chưa thể")
        self.assertContains(response, "Có 5 lỗi tương thích")
        self.assertContains(self.client.post(url, {}, follow=True), "Hãy chọn đủ")
        self.assertFalse(CartItem.objects.exists())

    def test_sold_out_part_adds_nothing(self):
        ProductVariant.objects.filter(sku=GOOD["case"]).update(on_hand=0)
        self.assertFalse(get_build(GOOD).can_add)
        with self.assertRaisesMessage(BuildError, "NZXT H5 Flow - Đen: Sản phẩm này đã hết hàng"):
            add_build_to_cart(cart_id=None, skus=GOOD)
        self.assertFalse(CartItem.objects.exists())
