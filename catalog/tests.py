import unicodedata
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import parse_qs

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.db import IntegrityError, connection, transaction
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from . import cloudinary, selectors
from .models import STATIC_DIR, Brand, Category, Product, ProductVariant
from .specs import SPEC_LABELS
from .templatetags.photos import photo_src

REQUIRED_SPECS = {
    "cpu": {"socket", "tdp_w"},
    "mainboard": {"socket", "ram_type", "form_factor"},
    "ram": {"ram_type", "capacity_gb"},
    "ssd": {"interface", "capacity_gb"},
    "gpu": {"tdp_w", "length_mm"},
    "psu": {"wattage_w"},
    "case": {"supported_form_factors", "max_gpu_length_mm"},
}


@override_settings(DEBUG=True)
class SeededTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        with override_settings(DEBUG=True):
            call_command("seed_demo", stdout=StringIO())


class SeedDemoTests(SeededTestCase):
    def test_catalogue_size_and_variants(self):
        self.assertEqual(Product.objects.count(), 36)
        for product in Product.objects.prefetch_related("variants"):
            self.assertIn(product.variants.count(), (1, 2, 3), product.name)

    def test_parts_have_specs_needed_for_compatibility(self):
        for variant in ProductVariant.objects.select_related("product__category"):
            required = REQUIRED_SPECS.get(variant.product.category.slug, set())
            self.assertLessEqual(required, variant.specs.keys(), variant.sku)

    def test_running_again_restores_stock_without_duplicates(self):
        ids = set(ProductVariant.objects.values_list("pk", flat=True))
        ProductVariant.objects.filter(sku="KB-G413-CB").update(on_hand=0)
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(set(ProductVariant.objects.values_list("pk", flat=True)), ids)
        self.assertEqual(ProductVariant.objects.get(sku="KB-G413-CB").on_hand, 18)

    def test_refuses_to_run_without_debug(self):
        with override_settings(DEBUG=False), self.assertRaises(CommandError):
            call_command("seed_demo", stdout=StringIO())

    def test_unaccent_is_enabled(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT unaccent('Bàn phím Đen')")
            self.assertEqual(cursor.fetchone()[0], "Ban phim Den")


class VariantConstraintTests(SeededTestCase):
    def assert_rejected(self, constraint, **values):
        with self.assertRaisesMessage(IntegrityError, constraint), transaction.atomic():
            ProductVariant.objects.filter(sku="KB-G413-CB").update(**values)

    def test_database_rejects_invalid_rows(self):
        self.assert_rejected("variant_sale_price_valid", sale_price=0)
        self.assert_rejected("variant_sale_price_valid", sale_price=2490001)
        self.assert_rejected("variant_on_hand_gte_0", on_hand=-1, reserved=-1)
        self.assert_rejected("variant_reserved_valid", reserved=-1)
        self.assert_rejected("variant_reserved_valid", reserved=19)


class CatalogAdminTests(SeededTestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.get(username="admin"))
        self.variant = ProductVariant.objects.get(sku="KB-G413-CB")

    def test_pages_render(self):
        for model in ("category", "brand", "product", "productvariant"):
            for page in ("changelist", "add"):
                url = reverse(f"admin:catalog_{model}_{page}")
                self.assertEqual(self.client.get(url).status_code, 200, url)
        url = reverse("admin:catalog_product_change", args=[self.variant.product_id])
        self.assertContains(self.client.get(url), "KB-G413-CB")

    def test_search_ignores_accents(self):
        url = reverse("admin:catalog_product_changelist")
        self.assertContains(self.client.get(url, {"q": "ban phim"}), "Bàn phím cơ Logitech G413")

    def save_variant(self, **changes):
        data = {
            "product": self.variant.product_id,
            "name": self.variant.name,
            "sku": self.variant.sku,
            "list_price": self.variant.list_price,
            "sale_price": self.variant.sale_price,
            "on_hand": self.variant.on_hand,
            "specs": "{}",
            "is_active": "on",
            **changes,
        }
        url = reverse("admin:catalog_productvariant_change", args=[self.variant.pk])
        return self.client.post(url, data)

    def test_stock_can_be_edited(self):
        self.assertEqual(self.save_variant(on_hand=25).status_code, 302)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.on_hand, 25)

    def test_invalid_stock_and_price_show_form_errors(self):
        ProductVariant.objects.filter(pk=self.variant.pk).update(reserved=5)
        self.assertContains(self.save_variant(on_hand=4), "nhỏ hơn số đang giữ")
        self.assertContains(self.save_variant(on_hand=-1), "Tồn kho không được âm")
        self.assertContains(self.save_variant(sale_price=9999999), "không vượt giá niêm yết")


class ListProductsTests(SeededTestCase):
    def names(self, **filters):
        return [product.name for product in selectors.list_products(**filters)]

    def test_search_ignores_accents_and_case(self):
        expected = {"Bàn phím cơ Logitech G413", "Bàn phím cơ không dây Keychron K2"}
        for query in ("ban phim", "BÀN PHÍM", unicodedata.normalize("NFD", "bàn phím")):
            self.assertEqual(set(self.names(query=query)), expected, query)

    def test_search_matches_words_in_any_order_brand_and_sku(self):
        self.assertEqual(self.names(query="logitech ban phim"), ["Bàn phím cơ Logitech G413"])
        self.assertEqual(self.names(query="KB-K2-RED"), ["Bàn phím cơ không dây Keychron K2"])
        self.assertIn("Card đồ họa ASUS Dual GeForce RTX 4060 OC 8GB", self.names(query="do hoa"))

    def test_search_for_printer_does_not_return_computer_parts(self):
        found = selectors.list_products(query="may in")
        self.assertEqual({product.category.slug for product in found}, {"may-in"})

    def test_search_with_only_symbols_finds_nothing(self):
        self.assertEqual(self.names(query=r"\ % ( ["), [])

    def test_parent_category_includes_children(self):
        found = selectors.list_products(category=Category.objects.get(slug="thiet-bi-in"))
        self.assertEqual({product.category.slug for product in found}, {"may-in", "muc-in"})

    def test_brand_filter(self):
        found = selectors.list_products(brands=Brand.objects.filter(slug__in=["amd", "dell"]))
        self.assertEqual({product.brand.slug for product in found}, {"amd", "dell"})

    def test_card_shows_the_variant_that_matches_the_price_range(self):
        product = selectors.list_products(price_min=1000000, price_max=1100000).get(
            slug="kingston-fury-beast-ddr4-3200"
        )
        self.assertEqual((product.sku, product.sale_price), ("RAM-KF-D4-16", 1050000))
        self.assertEqual(product.variant_count, 3)

    def test_price_sorting(self):
        prices = [p.sale_price for p in selectors.list_products(sort="price_asc")]
        self.assertEqual(prices, sorted(prices))
        prices = [p.sale_price for p in selectors.list_products(sort="price_desc")]
        self.assertEqual(prices, sorted(prices, reverse=True))

    def test_card_prefers_a_variant_in_stock(self):
        ProductVariant.objects.filter(sku="KB-G413-CB").update(on_hand=0)
        product = selectors.list_products().get(slug="logitech-g413")
        self.assertEqual(product.sku, "KB-G413-SV")

    def test_hidden_products_and_variants_are_left_out(self):
        Product.objects.filter(slug="logitech-g413").update(is_active=False)
        ProductVariant.objects.filter(product__slug="keychron-k2").update(is_active=False)
        self.assertEqual(self.names(query="ban phim"), [])


@override_settings(
    CLOUDINARY_CLOUD_NAME="demo",
    CLOUDINARY_API_KEY="key",
    CLOUDINARY_API_SECRET="abcd",
    CLOUDINARY_FOLDER="PC ZONE",
)
class CloudinaryTests(SimpleTestCase):
    path = "catalog/products/logitech-g413.webp"
    url = "https://res.cloudinary.com/demo/image/upload/f_auto,q_auto/PC%20ZONE/products/logitech-g413"

    def test_signature_matches_the_example_in_the_documentation(self):
        params = {
            "timestamp": "1315060510",
            "public_id": "sample_image",
            "eager": "w_400,h_300,c_pad|w_260,h_200,c_crop",
        }
        self.assertEqual(
            cloudinary.sign(params, "abcd"), "bfd09f95f331f558cbd1320e67aa8d488770583e"
        )

    def test_photo_comes_from_the_cloud_with_a_local_fallback(self):
        html = photo_src(self.path)
        self.assertIn(f'src="{self.url}"', html)
        self.assertIn(f'data-local="/static/{self.path}"', html)
        with override_settings(CLOUDINARY_CLOUD_NAME=""):
            self.assertEqual(photo_src(self.path), f'src="/static/{self.path}"')

    @patch("catalog.cloudinary.urlopen")
    def test_upload_never_sends_the_secret(self, urlopen):
        urlopen.return_value.__enter__.return_value = StringIO('{"secure_url": "https://x"}')
        self.assertEqual(cloudinary.upload(self.path, b"photo"), "https://x")
        sent = parse_qs(urlopen.call_args.kwargs["data"].decode())
        self.assertEqual(sent["public_id"], ["PC ZONE/products/logitech-g413"])
        self.assertEqual(sent["asset_folder"], ["PC ZONE/products"])
        self.assertNotIn("abcd", [value for values in sent.values() for value in values])

    @patch("catalog.management.commands.upload_images.upload")
    def test_command_needs_the_keys_and_stops_when_they_are_wrong(self, upload):
        with override_settings(CLOUDINARY_API_SECRET=""):
            with self.assertRaisesMessage(CommandError, "CLOUDINARY_API_SECRET"):
                call_command("upload_images")
        upload.assert_not_called()
        upload.side_effect = cloudinary.CloudinaryError("Invalid Signature")
        with self.assertRaisesMessage(CommandError, "Invalid Signature"):
            call_command("upload_images")
        upload.assert_called_once()

    @patch("catalog.management.commands.upload_images.upload")
    def test_command_uploads_every_photo(self, upload):
        call_command("upload_images", stdout=StringIO())
        sent = [call.args[0] for call in upload.call_args_list]
        self.assertIn(self.path, sent)
        self.assertIn("catalog/brand/logo.webp", sent)
        self.assertEqual(len(sent), len(set(sent)))


class CatalogPageTests(SeededTestCase):
    def test_home(self):
        response = self.client.get(reverse("catalog:home"))
        self.assertContains(response, "Sản phẩm nổi bật")
        self.assertContains(response, "/static/catalog/categories/", count=12)
        self.assertNotContains(response, "Techpro")

    def test_list_combines_filters(self):
        response = self.client.get(
            reverse("catalog:product_list"),
            {"category": "ban-phim", "brand": "logitech", "price_max": "2000000"},
        )
        self.assertContains(response, "1.990.000đ")
        self.assertContains(response, 'value="2000000"')
        self.assertEqual(response.context["page"].paginator.count, 1)

    def test_list_runs_a_fixed_number_of_queries(self):
        # Count, page, brand options, category menu (roots + children).
        with self.assertNumQueries(5):
            self.client.get(reverse("catalog:product_list"))

    def test_bad_parameters_never_crash(self):
        for params in (
            {"category": "khong-co"},
            {"brand": "khong-co"},
            {"price_min": "abc"},
            {"price_min": "9" * 30},
            {"price_min": "500", "price_max": "100"},
            {"sort": "x"},
            {"page": "999"},
            {"q": "\x00"},
            {"q": "x" * 500},
        ):
            response = self.client.get(reverse("catalog:product_list"), params)
            self.assertEqual(response.status_code, 200, params)

    def test_detail_shows_the_selected_variant(self):
        url = reverse("catalog:product_detail", args=["kingston-fury-beast-ddr4-3200"])
        response = self.client.get(url, {"v": "RAM-KF-D4-32"})
        self.assertContains(response, "1.990.000đ")
        self.assertContains(response, "Còn hàng: 20 sản phẩm")
        self.assertContains(response, "32 GB")
        self.assertEqual(self.client.get(url, {"v": "sai"}).context["variant"].sku, "RAM-KF-D4-8")

    def test_detail_sold_out_and_missing(self):
        url = reverse("catalog:product_detail", args=["logitech-m170"])
        self.assertContains(self.client.get(url, {"v": "MOUSE-M170-BL"}), "đã hết hàng")
        missing = reverse("catalog:product_detail", args=["khong-co"])
        self.assertEqual(self.client.get(missing).status_code, 404)

    def test_every_seeded_spec_has_a_label(self):
        used = {key for specs in ProductVariant.objects.values_list("specs", flat=True) for key in specs}
        self.assertLessEqual(used, SPEC_LABELS.keys())

    def test_specs_compare_all_variants(self):
        url = reverse("catalog:product_detail", args=["kingston-fury-beast-ddr4-3200"])
        rows = {row["label"]: row["cells"] for row in self.client.get(url).context["specs"]}
        self.assertEqual([cell["value"] for cell in rows["Dung lượng"]], [8, 16, 32])

    def test_related_products_start_with_the_same_category(self):
        keyboard = Product.objects.get(slug="logitech-g413")
        related = selectors.related_products(keyboard)
        self.assertEqual(len(related), 4)
        self.assertEqual(related[0].slug, "keychron-k2")
        self.assertNotIn(keyboard, related)
        self.assertEqual({p.category.parent.slug for p in related}, {"phu-kien"})
        self.assertEqual(len({p.pk for p in related}), 4)

    def test_photo_is_shown_and_missing_photo_falls_back_to_illustration(self):
        url = reverse("catalog:product_detail", args=["logitech-g413"])
        photo = "/static/catalog/products/logitech-g413.webp"
        self.assertContains(self.client.get(url), photo)
        with TemporaryDirectory() as empty, patch("catalog.models.STATIC_DIR", Path(empty)):
            response = self.client.get(url)
        self.assertNotContains(response, "/static/catalog/products/")
        self.assertContains(response, "<svg viewBox")

    def test_every_photo_belongs_to_a_product(self):
        slugs = set(Product.objects.values_list("slug", flat=True))
        photos = {path.stem for path in (STATIC_DIR / "catalog/products").iterdir()}
        self.assertLessEqual(photos, slugs)

    def test_every_product_page_renders(self):
        for product in Product.objects.all():
            url = reverse("catalog:product_detail", args=[product.slug])
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_card_adds_the_shown_variant_to_the_cart(self):
        page = self.client.get(reverse("catalog:home"))
        first = page.context["deals"][0]
        self.assertContains(page, f'name="sku" value="{first.sku}"')
        self.client.post(reverse("cart:add"), {"sku": first.sku, "quantity": 1})
        self.assertContains(self.client.get(reverse("cart:detail")), first.name)

    def test_card_shows_the_average_of_visible_reviews_only(self):
        product = selectors.list_products().get(slug="logitech-g413")
        self.assertEqual((product.review_count, product.review_average), (4, 4.25))
        product.reviews.filter(rating=3).update(is_visible=False)
        product = selectors.list_products().get(slug="logitech-g413")
        self.assertEqual(product.review_count, 3)

    def test_favorite_is_saved_then_removed(self):
        product = Product.objects.get(slug="logitech-g413")
        url = reverse("catalog:toggle_favorite", args=[product.slug])
        page = reverse("catalog:favorites")
        self.assertEqual(self.client.get(url).status_code, 405)
        added = self.client.post(url, headers={"accept": "application/json"})
        self.assertEqual(added.json(), {"active": True, "count": 1})
        self.assertContains(self.client.get(page), product.name)
        self.assertRedirects(self.client.post(url, {"next": page}), page)
        self.assertNotContains(self.client.get(page), product.name)

    def test_favorite_ignores_outside_addresses_and_unknown_products(self):
        url = reverse("catalog:toggle_favorite", args=["logitech-g413"])
        response = self.client.post(url, {"next": "https://example.com/"})
        self.assertRedirects(response, reverse("catalog:favorites"))
        missing = reverse("catalog:toggle_favorite", args=["khong-co"])
        self.assertEqual(self.client.post(missing).status_code, 404)
