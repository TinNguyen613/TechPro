from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from accounts.services import register_customer
from cart.services import add_item
from catalog.models import Product
from orders.services import change_status
from orders.tests import create_variants, order_cart

from .models import Review
from .selectors import product_reviews
from .services import ReviewError, submit_review, upsert_demo_review


class ReviewTests(TestCase):
    def setUp(self):
        create_variants(A=5)
        self.product = Product.objects.get()
        self.user = self.new_user("a@example.com")
        self.order = order_cart(add_item(cart_id=None, sku="A", quantity=1), user=self.user)
        self.page = reverse("catalog:product_detail", args=[self.product.slug])
        self.url = reverse("reviews:submit", args=[self.product.slug])

    def new_user(self, email):
        return register_customer(full_name="Nguyễn Văn A", email=email, password="x")

    def deliver(self):
        for status in ("confirmed", "shipping", "delivered"):
            change_status(order_id=self.order.pk, new_status=status)

    def post(self, **data):
        return self.client.post(self.url, {"rating": 5, "comment": "Tốt", **data}, follow=True)

    def test_only_customers_who_received_the_product_may_review(self):
        with self.assertRaises(ReviewError):
            submit_review(user=self.user, product=self.product, rating=5, comment="")
        self.deliver()
        with self.assertRaises(ReviewError):
            submit_review(
                user=self.new_user("b@example.com"), product=self.product, rating=5, comment=""
            )
        submit_review(user=self.user, product=self.product, rating=5, comment="")
        self.assertEqual(Review.objects.count(), 1)

    def test_page_offers_the_form_only_after_delivery(self):
        self.assertContains(self.client.get(self.page), "để đánh giá sản phẩm bạn đã mua")
        self.client.force_login(self.user)
        self.assertContains(self.client.get(self.page), "sau khi đã nhận sản phẩm")
        self.deliver()
        self.assertContains(self.client.get(self.page), "Viết đánh giá")

    def test_second_review_replaces_the_first(self):
        self.deliver()
        self.client.force_login(self.user)
        self.assertContains(self.post(), "Đã lưu đánh giá")
        self.assertContains(self.post(rating=2, comment="Đổi ý"), "Đổi ý")
        self.assertEqual(Review.objects.get().rating, 2)

    def test_bad_input_and_anonymous_posts_save_nothing(self):
        self.assertRedirects(
            self.client.post(self.url, {"rating": 5}),
            f"{reverse('accounts:login')}?next={self.page}",
        )
        self.deliver()
        self.client.force_login(self.user)
        self.assertContains(self.post(rating=6), "từ 1 đến 5")
        self.assertContains(self.post(rating=""), "Hãy chọn số sao")
        self.assertContains(self.post(comment="x" * 1001), "tối đa 1000")
        self.assertFalse(Review.objects.exists())

    def test_comment_is_escaped(self):
        self.deliver()
        self.client.force_login(self.user)
        self.assertNotContains(self.post(comment="<script>x</script>"), "<script>x")

    def test_summary_skips_hidden_reviews(self):
        for number, rating in enumerate((5, 4, 1)):
            upsert_demo_review(
                user=self.new_user(f"r{number}@example.com"), product=self.product,
                rating=rating, comment=f"Nhận xét {number}",
            )
        Review.objects.filter(rating=1).update(is_visible=False)
        summary = product_reviews(self.product)
        self.assertEqual((summary["total"], summary["average"]), (2, 4.5))
        self.assertEqual(summary["stars"], "★★★★★")
        response = self.client.get(self.page)
        self.assertContains(response, "4,5")
        self.assertNotContains(response, "Nhận xét 2")

    def test_database_rejects_bad_rating_and_duplicates(self):
        review = Review.objects.create(product=self.product, user=self.user, rating=3)
        with self.assertRaisesMessage(IntegrityError, "review_rating_1_5"), transaction.atomic():
            Review.objects.update(rating=6)
        review.pk = None
        with self.assertRaisesMessage(IntegrityError, "review_product_user_uniq"):
            review.save(force_insert=True)

    def test_admin_can_hide_a_review(self):
        review = Review.objects.create(product=self.product, user=self.user, rating=3)
        self.client.force_login(get_user_model().objects.create_superuser("boss"))
        self.assertContains(self.client.get(reverse("admin:reviews_review_changelist")), "Chuột")
        self.client.post(reverse("admin:reviews_review_change", args=[review.pk]), {})
        review.refresh_from_db()
        self.assertFalse(review.is_visible)
