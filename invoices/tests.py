import base64
from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch
from xml.etree import ElementTree as ET

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from accounts.tests import register
from cart.services import add_item
from catalog.models import ProductVariant
from orders.models import Order
from orders.services import change_status
from orders.tests import create_variants, order_cart
from orders.views import ORDERS_KEY
from pricing.services import save_price_table

from . import services
from .apps import STAFF_GROUP
from .calculation import CalculationError, calculate
from .formatting import amount_in_words, format_number
from .images import ImageError, clean_png, data_url, signature_from_data_url
from .models import BusinessInformation, Invoice, InvoiceItem
from .providers import IssueResult, ProviderError

D = Decimal


def png(size=(60, 30), color="navy"):
    output = BytesIO()
    Image.new("RGBA", size, color).save(output, "PNG")
    return output.getvalue()


class CalculationTests(SimpleTestCase):
    def test_vat_is_added_per_line(self):
        lines, totals = calculate(
            [(2, D(100_000), D(8)), (1, D(300_000), D(10)), (1, D(50_000), D(0))],
            includes_vat=False,
        )
        self.assertEqual([line.vat for line in lines], [16_000, 30_000, 0])
        self.assertEqual(
            (totals.goods_total, totals.taxable_total, totals.vat_total, totals.grand_total),
            (550_000, 550_000, 46_000, 596_000),
        )

    def test_discount_lowers_the_taxable_amount(self):
        lines, totals = calculate(
            [(1, D(100), D(10)), (1, D(100), D(10)), (1, D(100), D(10))],
            discount=D(100), includes_vat=False,
        )
        self.assertEqual(sorted(line.discount for line in lines), [33, 33, 34])
        self.assertEqual((totals.discount, totals.taxable_total), (100, 200))

    def test_total_stays_what_the_customer_paid(self):
        for price, quantity, discount in ((99_999, 7, 12_345), (1, 1, 0), (1_990_000, 3, 1)):
            for rate in (D(0), D(5), D(8), D(10), D("7.25")):
                with self.subTest(price=price, rate=rate):
                    lines, totals = calculate(
                        [(quantity, D(price), rate), (1, D(30_000), D(8))],
                        discount=D(discount), includes_vat=True,
                    )
                    self.assertEqual(totals.grand_total, price * quantity + 30_000 - discount)
                    for line in lines:
                        self.assertEqual(line.taxable, line.amount - line.discount)
                        self.assertLessEqual(
                            abs(line.vat - line.taxable * (rate if line is lines[0] else 8) / 100), 1
                        )

    def test_half_a_dong_of_vat_rounds_up(self):
        lines, _ = calculate([(1, D(5), D(10))], includes_vat=False)
        self.assertEqual(lines[0].vat, 1)

    def test_discount_limits(self):
        for discount in (D(-1), D(101)):
            with self.assertRaises(CalculationError):
                calculate([(1, D(100), D(10))], discount=discount, includes_vat=True)

    def test_nothing_to_add_up(self):
        self.assertEqual(calculate([], includes_vat=True)[1].grand_total, 0)


class FormattingTests(SimpleTestCase):
    def test_amount_in_words(self):
        for amount, words in (
            (0, "Không đồng"),
            (5, "Năm đồng"),
            (15, "Mười lăm đồng"),
            (21, "Hai mươi mốt đồng"),
            (105, "Một trăm linh năm đồng"),
            (1_000, "Một nghìn đồng"),
            (1_005, "Một nghìn không trăm linh năm đồng"),
            (2_440_000, "Hai triệu bốn trăm bốn mươi nghìn đồng"),
            (1_000_000_001, "Một tỷ không trăm linh một đồng"),
            (12_345_678_910,
             "Mười hai tỷ ba trăm bốn mươi lăm triệu sáu trăm bảy mươi tám nghìn "
             "chín trăm mười đồng"),
            (-50_000, "Âm năm mươi nghìn đồng"),
        ):
            with self.subTest(amount=amount):
                self.assertEqual(amount_in_words(D(amount)), words)

    def test_numbers(self):
        self.assertEqual(format_number(D("1234567.5000")), "1.234.567,5")
        self.assertEqual(format_number(D("-1000")), "-1.000")


class ImageTests(SimpleTestCase):
    def test_a_signature_is_written_again_as_a_small_png(self):
        clean = signature_from_data_url(data_url(png((900, 900))))
        with Image.open(BytesIO(clean)) as image:
            self.assertEqual((image.format, image.size), ("PNG", (240, 240)))

    def test_anything_else_is_refused(self):
        script = base64.b64encode(b"<svg onload=alert(1)>").decode()
        for text in ("javascript:1", "data:image/svg+xml;base64," + script,
                     "data:image/png;base64," + script, "data:image/png;base64,***"):
            with self.subTest(text=text), self.assertRaises(ImageError):
                signature_from_data_url(text)
        with self.assertRaises(ImageError):
            clean_png(png((2001, 10)), (600, 240))


class InvoiceTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        create_variants(A=9, B=9)
        cls.a, cls.b = ProductVariant.objects.order_by("sku")
        users = get_user_model().objects
        cls.admin = users.create_superuser("boss")
        cls.staff = users.create_user("staff", is_staff=True)
        cls.staff.groups.add(Group.objects.get(name=STAFF_GROUP))
        save_price_table(
            rows={cls.a.pk: {"cost_price": D(77_777), "markup_percent": None,
                             "vat_rate": D(8), "quantity": 2}},
            user=cls.admin,
        )
        services.add_demo_business(
            name="Công ty PCZONE", tax_code="0123456789", address="Tuy Hòa", phone="0900000000",
            email="shop@example.com", representative="Trần B",
        )

    def place_order(self, user=None):
        order_cart(add_item(cart_id=None, sku="A", quantity=2))
        order = Order.objects.latest("pk")
        if user:
            Order.objects.filter(pk=order.pk).update(user=user)
            order.refresh_from_db()
        return order

    def fill_rates(self, invoice):
        invoice.items.filter(vat_rate=None).update(vat_rate=10)

    def draft(self, order=None):
        order = order or self.place_order()
        return services.request_invoice(order=order, data={}, user=None)

    def issued(self, order=None):
        invoice = self.draft(order)
        self.fill_rates(invoice)
        return services.issue(code=invoice.code, user=self.admin)

    def form_data(self, **changes):
        return {
            "customer_type": "individual", "buyer_name": "Nguyễn Văn A", "company_name": "",
            "buyer_tax_code": "", "buyer_address": "1 Lê Lợi", "buyer_email": "", "buyer_phone": "",
            "payment_method": "cash", "input_discount": "", "seller_signer": "",
            "seller_image": "", "buyer_signer": "", "buyer_image": "",
            "line_variant_id": [self.a.pk, ""], "line_description": ["Chuột", "Lắp đặt"],
            "line_unit": ["Cái", "Lần"], "line_quantity": ["2", "1"],
            "line_input_price": ["100.000", "50.000"], "line_vat_rate": ["8", "10"], **changes,
        }


class InvoiceServiceTests(InvoiceTestCase):
    def test_draft_from_an_order_matches_the_order_total(self):
        order = self.place_order()
        invoice = self.draft(order)
        self.assertEqual(invoice.grand_total, order.total)
        self.assertEqual(invoice.items.count(), 2 if order.shipping_fee else 1)
        item = invoice.items.get(variant=self.a)
        self.assertEqual((item.cost_price, item.markup_percent, item.vat_rate), (77_777, 20, 8))

    def test_one_original_per_order_until_it_is_cancelled(self):
        order = self.place_order()
        first = self.draft(order)
        with self.assertRaisesMessage(services.InvoiceError, "đã có hóa đơn"):
            self.draft(order)
        services.cancel(code=first.code, user=self.admin, reason="Nhầm")
        self.assertNotEqual(self.draft(order).code, first.code)

    def test_issuing_needs_vat_rates_and_freezes_the_seller(self):
        invoice = self.draft()
        with self.assertRaisesMessage(services.InvoiceError, "Chưa có thuế suất VAT"):
            services.issue(code=invoice.code, user=self.admin)
        self.fill_rates(invoice)
        invoice = services.issue(code=invoice.code, user=self.admin)
        BusinessInformation.objects.update(name="Tên mới")
        save_price_table(
            rows={self.a.pk: {"cost_price": D(1), "markup_percent": None, "vat_rate": D(8),
                              "quantity": 1}},
            user=self.admin,
        )
        invoice.refresh_from_db()
        self.assertEqual((invoice.status, invoice.seller_name), ("issued", "Công ty PCZONE"))
        self.assertEqual(invoice.items.get(variant=self.a).cost_price, 77_777)
        self.assertFalse(invoice.is_legal)

    def test_an_issued_invoice_is_closed(self):
        invoice = self.issued()
        for action in (
            lambda: services.save_draft(
                data={}, lines=[{"quantity": 1, "input_price": D(1), "vat_rate": D(0),
                                 "description": "x", "unit": "x", "variant_id": None}],
                user=self.admin, code=invoice.code),
            lambda: services.issue(code=invoice.code, user=self.admin),
            lambda: services.submit(code=invoice.code, user=self.admin),
            lambda: services.cancel(code=invoice.code, user=self.admin, reason="x"),
        ):
            with self.assertRaises(services.InvoiceError):
                action()

    def test_replacement(self):
        original = self.issued()
        draft = services.start_correction(
            code=original.code, kind="replacement", reason="Sai tên", user=self.admin
        )
        original.refresh_from_db()
        self.assertEqual((original.status, draft.grand_total), ("issued", original.grand_total))
        with self.assertRaisesMessage(services.InvoiceError, "chưa xong"):
            services.start_correction(
                code=original.code, kind="adjustment", reason="x", user=self.admin
            )
        services.issue(code=draft.code, user=self.admin)
        original.refresh_from_db()
        self.assertEqual(original.status, "replaced")
        with self.assertRaises(services.InvoiceError):
            services.start_correction(
                code=original.code, kind="adjustment", reason="x", user=self.admin
            )

    def test_adjustment_records_only_the_difference(self):
        original = self.issued()
        total = original.grand_total
        draft = services.start_correction(
            code=original.code, kind="adjustment", reason="Trả 1", user=self.admin
        )
        with self.assertRaisesMessage(services.InvoiceError, "ít nhất một dòng"):
            services.issue(code=draft.code, user=self.admin)
        line = {"variant_id": self.a.pk, "description": "Chuột", "unit": "Cái", "quantity": -1,
                "input_price": D(108_000), "vat_rate": D(8)}
        services.save_draft(data={}, lines=[line], user=self.admin, code=draft.code)
        draft = services.issue(code=draft.code, user=self.admin)
        original.refresh_from_db()
        self.assertEqual((draft.vat_total, draft.grand_total), (-8_000, -108_000))
        self.assertEqual((original.status, original.grand_total), ("adjusted", total))

    def test_negative_quantity_only_in_adjustments(self):
        line = {"variant_id": None, "description": "x", "unit": "x", "quantity": -1,
                "input_price": D(1), "vat_rate": D(0)}
        with self.assertRaisesMessage(services.InvoiceError, "hóa đơn điều chỉnh"):
            services.save_draft(data={}, lines=[line], user=self.admin)

    def test_no_invoice_for_a_cancelled_order(self):
        order = self.place_order()
        invoice = self.draft(order)
        self.fill_rates(invoice)
        change_status(order_id=order.pk, new_status="cancelled")
        with self.assertRaisesMessage(services.InvoiceError, "đã hủy"):
            services.issue(code=invoice.code, user=self.admin)
        services.cancel(code=invoice.code, user=self.admin, reason="Đơn hủy")
        order.refresh_from_db()
        with self.assertRaises(services.InvoiceError):
            self.draft(order)

    def test_provider_supplies_the_legal_number_or_refuses(self):
        class Real:
            def issue(self, invoice, items):
                return IssueResult(symbol="C26TYY", number="00000001", authority_code="M1")

        class Broken:
            def issue(self, invoice, items):
                raise ProviderError("sai chữ ký số")

        invoice = self.draft()
        self.fill_rates(invoice)
        with patch("invoices.services.get_provider", Broken):
            with self.assertRaisesMessage(services.InvoiceError, "sai chữ ký số"):
                services.issue(code=invoice.code, user=self.admin)
        invoice.refresh_from_db()
        self.assertEqual((invoice.status, invoice.issued_at), ("draft", None))
        with patch("invoices.services.get_provider", Real):
            self.assertTrue(services.issue(code=invoice.code, user=self.admin).is_legal)

    def test_database_refuses_wrong_amounts(self):
        invoice = self.draft()
        for queryset, values, constraint in (
            (Invoice.objects.filter(pk=invoice.pk), {"grand_total": 1}, "invoice_totals_match"),
            (InvoiceItem.objects.all(), {"taxable": 1}, "invoice_item_totals_match"),
            (InvoiceItem.objects.all(), {"quantity": 0}, "invoice_item_quantity_not_0"),
        ):
            with self.assertRaisesMessage(IntegrityError, constraint), transaction.atomic():
                queryset.update(**values)


class InvoicePageTests(InvoiceTestCase):
    def test_admin_creates_edits_and_issues(self):
        self.client.force_login(self.admin)
        order = self.place_order()
        create = reverse("invoices:create")
        page = self.client.get(create, {"don-hang": order.code})
        self.assertContains(page, order.full_name)
        signature = data_url(png())
        response = self.client.post(create, self.form_data(
            order=order.code, includes_vat="on", seller_signer="Trần B", seller_image=signature,
        ))
        invoice = Invoice.objects.get()
        self.assertRedirects(response, reverse("invoices:detail", args=[invoice.code]))
        self.assertEqual((invoice.order, invoice.grand_total), (order, 250_000))
        self.assertTrue(invoice.signatures.get().image)

        edit = reverse("invoices:edit", args=[invoice.code])
        self.assertContains(self.client.get(edit), "data:image/png;base64,")
        self.client.post(edit, self.form_data(line_quantity=["3", "1"]))
        invoice.refresh_from_db()
        self.assertEqual(invoice.grand_total, 324_000 + 55_000)
        self.assertFalse(invoice.signatures.exists())

        self.client.post(reverse("invoices:act", args=[invoice.code]), {"action": "issue"})
        page = self.client.get(reverse("invoices:detail", args=[invoice.code]))
        self.assertContains(page, "chưa phát hành qua hệ thống hóa đơn điện tử hợp pháp")
        self.assertContains(page, "Ba trăm bảy mươi chín nghìn đồng")
        self.assertRedirects(self.client.get(edit), page.request["PATH_INFO"])
        self.assertRedirects(
            self.client.get(create, {"don-hang": order.code}), page.request["PATH_INFO"]
        )

    def test_mistakes_are_shown_and_nothing_is_saved(self):
        self.client.force_login(self.admin)
        for changes, message in (
            ({"customer_type": "business"}, "Hãy nhập tên công ty"),
            ({"buyer_tax_code": "12"}, "Mã số thuế gồm"),
            ({"buyer_address": ""}, "Hãy nhập địa chỉ"),
            ({"line_vat_rate": ["8", "120"]}, "Tỷ lệ phải từ"),
            ({"line_quantity": ["0", "1"]}, "Số lượng phải khác 0"),
            ({"line_quantity": ["-1", "1"]}, "Số lượng phải từ 1"),
            ({"input_discount": "9.000.000"}, "Chiết khấu phải"),
            ({"line_input_price": ["99.999.999.999", "1"], "line_quantity": ["99999", "1"]},
             "quá lớn"),
            ({"buyer_image": data_url(png())}, "Hãy nhập tên người ký"),
            ({"buyer_image": "data:image/png;base64,AAAA", "buyer_signer": "A"}, "ảnh hợp lệ"),
        ):
            with self.subTest(message=message):
                response = self.client.post(reverse("invoices:create"), self.form_data(**changes))
                self.assertContains(response, message)
        self.assertFalse(Invoice.objects.exists())

    def test_preview_and_live_amounts_save_nothing(self):
        self.client.force_login(self.staff)
        response = self.client.post(reverse("invoices:preview"), self.form_data())
        self.assertContains(response, "271.000 đ")
        self.assertContains(response, "Công ty PCZONE")
        result = self.client.post(reverse("invoices:amounts"), self.form_data()).json()
        self.assertEqual((result["grand_total"], result["rows"][0]["vat"]), ("271.000", "16.000"))
        bad = self.form_data(line_input_price=["abc", "50.000"])
        result = self.client.post(reverse("invoices:amounts"), bad).json()
        self.assertEqual((result["rows"][0], result["grand_total"]), (None, "55.000"))
        self.assertFalse(Invoice.objects.exists())

    def test_from_price_table(self):
        url = reverse("invoices:create")
        self.client.force_login(self.admin)
        page = self.client.get(url, {"bang-gia": self.a.pk})
        self.assertContains(page, "93.332")  # 77.777 + 20%
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(url, {"bang-gia": self.a.pk}).status_code, 403)

    def test_staff_can_draft_but_not_issue_or_see_costs(self):
        self.client.force_login(self.staff)
        self.client.post(reverse("invoices:create"), self.form_data())
        invoice = Invoice.objects.get()
        page = self.client.get(reverse("invoices:detail", args=[invoice.code]))
        self.assertNotContains(page, "77.777")
        self.assertNotContains(page, "Giá vốn")
        self.assertNotContains(page, "Xác nhận phát hành")
        self.assertNotContains(self.client.get(reverse("invoices:create")), "77777")
        act = reverse("invoices:act", args=[invoice.code])
        for action in ("issue", "cancel", "return", "adjustment", "replacement"):
            self.assertEqual(self.client.post(act, {"action": action}).status_code, 403, action)
        self.assertEqual(self.client.post(act, {"action": "submit"}).status_code, 302)
        invoice.refresh_from_db()
        self.assertEqual(invoice.status, "pending")
        self.client.force_login(self.admin)
        self.assertContains(
            self.client.get(reverse("invoices:detail", args=[invoice.code])), "77.777"
        )

    def test_customers_cannot_open_management_pages(self):
        invoice = self.draft()
        self.client.force_login(register())
        for name, args in (("list", []), ("create", []), ("detail", [invoice.code]),
                           ("edit", [invoice.code]), ("pdf", [invoice.code]),
                           ("xml", [invoice.code])):
            response = self.client.get(reverse(f"invoices:{name}", args=args))
            self.assertEqual(response.status_code, 302, name)
            self.assertIn("/admin/login/", response.url)

    def test_list_filters(self):
        self.client.force_login(self.staff)
        first, second = self.draft(), self.issued()
        Invoice.objects.filter(pk=first.pk).update(
            company_name="Công ty Ánh Dương", buyer_tax_code="0312345678",
            created_at=timezone.now() - timedelta(days=10),
        )
        today = f"{timezone.localdate():%Y-%m-%d}"
        for query, expected in (
            ({}, {first, second}),
            ({"q": "anh duong"}, {first}),
            ({"q": "03123"}, {first}),
            ({"q": second.order.code}, {second}),
            ({"status": "issued"}, {second}),
            ({"first_day": today}, {second}),
            ({"last_day": f"{timezone.localdate() - timedelta(days=5):%Y-%m-%d}"}, {first}),
            ({"q": "không có"}, set()),
            ({"status": "bậy", "first_day": "x", "page": "x", "size": "x"}, {first, second}),
        ):
            with self.subTest(query=query):
                page = self.client.get(reverse("invoices:list"), query)
                self.assertEqual(set(page.context["page"]), expected)

    def test_order_admin_links(self):
        self.client.force_login(self.admin)
        order = self.place_order()
        changelist = reverse("admin:orders_order_changelist")
        link = f"{reverse('invoices:create')}?don-hang={order.code}"
        self.assertContains(self.client.get(changelist), link)
        change = self.client.get(reverse("admin:orders_order_change", args=[order.pk]))
        self.assertContains(change, link)
        invoice = self.draft(order)
        self.assertContains(
            self.client.get(changelist), reverse("invoices:detail", args=[invoice.code])
        )

    def test_business_information_page(self):
        self.client.force_login(self.admin)
        url = reverse("admin:invoices_businessinformation_change", args=[1])
        data = {"name": "Tên thật", "tax_code": "0123456789-001", "address": "A", "phone": "1",
                "email": "a@example.com", "representative": "B", "bank_account": ""}
        logo = SimpleUploadedFile("logo.png", png(), "image/png")
        self.assertEqual(self.client.post(url, {**data, "logo_file": logo}).status_code, 302)
        business = BusinessInformation.objects.get()
        self.assertEqual(business.name, "Tên thật")
        self.assertTrue(business.logo_url)
        self.client.post(url, {**data, "remove_logo": "on"})
        self.assertFalse(BusinessInformation.objects.get().logo)
        fake = SimpleUploadedFile("logo.png", b"<svg/>", "image/png")
        self.assertEqual(self.client.post(url, {**data, "logo_file": fake}).status_code, 200)


class ExportTests(InvoiceTestCase):
    def test_pdf_and_xml(self):
        self.client.force_login(self.staff)
        invoice = self.issued()
        response = self.client.get(reverse("invoices:pdf", args=[invoice.code]))
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))
        response = self.client.get(reverse("invoices:xml", args=[invoice.code]))
        root = ET.fromstring(response.content)
        self.assertEqual(root.findtext(".//TToan/TgTTTBSo"), str(invoice.grand_total))
        self.assertNotIn(b"77777", response.content)

    def test_many_lines_and_long_text(self):
        line = {"variant_id": None, "description": "Sản phẩm <b>&</b> " + "dài " * 50,
                "unit": "Cái", "quantity": 1, "input_price": D(1_000), "vat_rate": D(8)}
        invoice = services.save_draft(
            data={"buyer_name": "A", "buyer_address": "B"}, lines=[line] * 120, user=self.admin,
            signatures={"buyer": {"signer_name": "A", "image": png()}},
        )
        self.client.force_login(self.admin)
        response = self.client.get(reverse("invoices:pdf", args=[invoice.code]))
        self.assertGreater(response.content.count(b"/Type /Page\n"), 3)


class CustomerPageTests(InvoiceTestCase):
    def setUp(self):
        self.customer = register()
        self.order = self.place_order(self.customer)
        self.url = reverse("invoices:customer", args=[self.order.code])
        self.data = {"customer_type": "business", "buyer_name": "A", "company_name": "Công ty X",
                     "buyer_tax_code": "0312345678", "buyer_address": "Tuy Hòa"}

    def document_urls(self, invoice):
        args = [self.order.code, invoice.code]
        return [reverse("invoices:customer_document", args=args),
                reverse("invoices:customer_pdf", args=args)]

    def test_request_then_view_the_issued_invoice(self):
        self.client.force_login(self.customer)
        self.assertContains(
            self.client.get(reverse("orders:detail", args=[self.order.code])), self.url
        )
        response = self.client.post(self.url, {**self.data, "buyer_tax_code": "1"})
        self.assertContains(response, "Mã số thuế gồm")
        response = self.client.post(self.url, self.data, follow=True)
        self.assertContains(response, "Yêu cầu đã được ghi nhận")
        invoice = Invoice.objects.get()
        self.assertTrue(invoice.requested_by_customer)
        self.assertEqual(invoice.grand_total, self.order.total)
        self.client.post(self.url, self.data)
        self.assertEqual(Invoice.objects.count(), 1)

        for url in self.document_urls(invoice):  # still a draft
            self.assertEqual(self.client.get(url).status_code, 404)
        self.fill_rates(invoice)
        services.issue(code=invoice.code, user=self.admin)
        page = self.client.get(self.document_urls(invoice)[0])
        self.assertContains(page, "Công ty X")
        for secret in ("77.777", "77777", "Giá vốn", "Lãi"):
            self.assertNotContains(page, secret)
        self.assertEqual(self.client.get(self.document_urls(invoice)[1]).status_code, 200)

    def test_other_people_get_nothing(self):
        invoice = self.issued(self.order)
        for user in (None, register("b@example.com")):
            self.client.logout()
            if user:
                self.client.force_login(user)
            for url in [self.url, *self.document_urls(invoice)]:
                self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(self.url, self.data).status_code, 404)

    def test_an_invoice_of_another_order_is_not_reachable(self):
        other = self.issued()
        self.client.force_login(self.customer)
        for url in self.document_urls(other):
            self.assertEqual(self.client.get(url).status_code, 404)

    def test_guest_with_the_order_in_the_session(self):
        session = self.client.session
        session[ORDERS_KEY] = [self.order.code]
        session.save()
        self.client.post(self.url, self.data)
        self.assertIsNone(Invoice.objects.get().created_by)
