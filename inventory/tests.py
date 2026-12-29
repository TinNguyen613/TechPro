from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from catalog.models import ProductVariant
from orders.tests import create_variants, on_hand

from .models import StockReceipt, StockReceiptItem
from .services import ReceiptError, create_receipt, upsert_supplier


class ReceiptTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        create_variants(A=5, B=0)
        cls.a, cls.b = (ProductVariant.objects.get(sku=sku) for sku in "AB")
        cls.supplier = upsert_supplier(name="Nhà cung cấp thử")
        cls.user = get_user_model().objects.create_superuser("boss")

    def receive(self, *lines):
        return create_receipt(
            supplier=self.supplier, received_on=timezone.localdate(), note="", lines=lines,
            created_by=self.user,
        )


class CreateReceiptTests(ReceiptTestCase):
    def test_adds_stock_and_totals(self):
        receipt = self.receive((self.a.pk, 10, 50000), (self.b.pk, 3, 20000))
        self.assertEqual(receipt.total, 560000)
        self.assertEqual((on_hand("A"), on_hand("B")), (15, 3))
        self.assertEqual(
            list(receipt.items.values_list("line_total", flat=True)), [500000, 60000]
        )

    def test_a_bad_line_leaves_everything_unchanged(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.receive((self.a.pk, 10, 50000), (self.b.pk, 0, 20000))
        self.assertEqual(on_hand("A"), 5)
        self.assertFalse(StockReceipt.objects.exists())

    def test_empty_or_repeated_lines_are_refused(self):
        for lines in ([], [(self.a.pk, 1, 1), (self.a.pk, 2, 1)]):
            with self.assertRaises(ReceiptError):
                self.receive(*lines)

    def test_database_rejects_wrong_totals(self):
        self.receive((self.a.pk, 1, 1000))
        with self.assertRaisesMessage(IntegrityError, "receipt_item_line_total_matches"):
            StockReceiptItem.objects.update(line_total=1)


class ReceiptAdminTests(ReceiptTestCase):
    def setUp(self):
        self.client.force_login(self.user)
        self.url = reverse("admin:inventory_stockreceipt_add")

    def submit(self, *lines, **changes):
        data = {
            "supplier": self.supplier.pk,
            "received_on": timezone.localdate().strftime("%d/%m/%Y"),
            "note": "Nhập hàng đợt 1",
            "items-TOTAL_FORMS": len(lines),
            "items-INITIAL_FORMS": 0,
            **changes,
        }
        for index, (variant, quantity, unit_cost) in enumerate(lines):
            data[f"items-{index}-variant"] = variant.pk
            data[f"items-{index}-quantity"] = quantity
            data[f"items-{index}-unit_cost"] = unit_cost
        return self.client.post(self.url, data, follow=True)

    def test_saving_the_form_adds_stock_once(self):
        response = self.submit((self.a, 10, 890000), (self.b, 5, 120000))
        receipt = StockReceipt.objects.get()
        self.assertContains(response, receipt.code)
        self.assertEqual((receipt.total, receipt.created_by), (9500000, self.user))
        self.assertEqual((on_hand("A"), on_hand("B")), (15, 5))

    def test_saved_receipt_is_read_only(self):
        receipt = self.receive((self.a.pk, 10, 890000))
        url = reverse("admin:inventory_stockreceipt_change", args=[receipt.pk])
        self.assertContains(self.client.get(url), "8.900.000")
        self.assertEqual(self.client.post(url, {}).status_code, 403)
        self.assertContains(
            self.client.get(reverse("admin:inventory_stockreceipt_changelist")), receipt.code
        )

    def test_mistakes_show_form_errors_and_change_nothing(self):
        tomorrow = timezone.localdate() + timedelta(days=1)
        for response, message in (
            (self.submit(), "errornote"),
            (self.submit((self.a, 0, 1000)), "lớn hơn hoặc bằng với 1"),
            (self.submit((self.a, 1, -5)), "lớn hơn hoặc bằng với 1"),
            (self.submit((self.a, 1, 1000), (self.a, 2, 1000)), "trùng"),
            (
                self.submit((self.a, 1, 1000), received_on=tomorrow.strftime("%d/%m/%Y")),
                "không được ở tương lai",
            ),
        ):
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, message)
        self.assertFalse(StockReceipt.objects.exists())
        self.assertEqual(on_hand("A"), 5)
