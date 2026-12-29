"""Made-up reviews for the demo, written by accounts named "Khách demo"."""

from accounts.services import upsert_demo_customer
from catalog.models import Product

from .services import upsert_demo_review

# (product slug, customer number, rating, comment)
REVIEWS = [
    ("logitech-g413", 1, 5, "Phím gõ chắc tay, khung nhôm đẹp."),
    ("logitech-g413", 2, 4, "Gõ tốt, tiếng phím hơi lớn khi làm việc ban đêm."),
    ("logitech-g413", 3, 5, "Đóng gói cẩn thận, giao đúng phiên bản đã chọn."),
    ("logitech-g413", 4, 3, "Dùng ổn nhưng dây hơi cứng."),
    ("keychron-k2", 2, 5, "Nhỏ gọn, kết nối không dây ổn định."),
    ("keychron-k2", 5, 4, "Bàn phím hơi cao, nên dùng thêm kê tay."),
    ("logitech-g102-lightsync", 1, 5, "Nhẹ, bấm nhạy, hợp với tầm giá."),
    ("logitech-g102-lightsync", 3, 4, "Dùng tốt cho cả học tập và chơi game."),
    ("logitech-g102-lightsync", 6, 4, "Vừa tay, dây hơi ngắn so với bàn của tôi."),
    ("canon-lbp6030", 4, 5, "Bản in rõ nét, máy gọn."),
    ("canon-lbp6030", 5, 4, "In nhanh, cài đặt dễ."),
    ("epson-ecotank-l3250", 6, 5, "In màu tiết kiệm mực, kết nối Wi-Fi tiện."),
]


def seed_reviews():
    users = {
        number: upsert_demo_customer(
            email=f"danhgia{number:02d}@example.com", full_name=f"Khách demo {number:02d}"
        )
        for number in {number for _, number, _, _ in REVIEWS}
    }
    for slug, number, rating, comment in REVIEWS:
        upsert_demo_review(
            user=users[number],
            product=Product.objects.get(slug=slug),
            rating=rating,
            comment=comment,
        )
