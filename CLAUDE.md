# TechPro (bản demo): quy tắc dự án
Giao diện: tiếng Việt. Mã, tên biến, commit: tiếng Anh. Tiền: số nguyên VNĐ (BigIntegerField). Múi giờ Asia/Ho_Chi_Minh.

## Stack (bản demo, KHÔNG thêm gì khác)
Python 3.12+, Django 5.2 LTS, Django Template + Tailwind (CDN), PostgreSQL chạy bằng Docker Compose.
Không dùng Next.js, DRF, Celery, Redis. VNPay chỉ là trang giả lập.

## Kiến trúc
- Mỗi app: models.py, services.py (MỌI thao tác ghi), selectors.py (chỉ đọc/lọc/tìm), views.py, urls.py, admin.py, tests.py.
- View chỉ nhận/kiểm tra/trả dữ liệu, không chứa nghiệp vụ.
- Ghi quan trọng nằm trong services, chạy trong transaction.atomic().

## Dữ liệu
- Product tách khỏi ProductVariant; `specs` là JSONField.
- Ràng buộc ở CSDL (Meta.constraints): giá bán > 0 và <= giá niêm yết; tồn >= 0; reserved >= 0 và <= on_hand; số lượng dòng giỏ 1..99; total = subtotal - discount + shipping_fee; line_total = unit_price * quantity.
- FK tiền/kho dùng PROTECT. Không xóa cứng dữ liệu tiền/kho.
- Giá do máy chủ tính bằng MỘT hàm duy nhất `pricing.calculate`.

## An toàn đồng thời
- Đặt hàng: transaction.atomic + select_for_update trên các dòng tồn kho, khóa theo id tăng dần.
- Khóa idempotency: UNIQUE (email, idempotency_key); gửi lại trả đơn cũ, không tạo đơn mới.
- Tìm kiếm không dấu: extension unaccent trên PostgreSQL.

## Cách làm việc
- Chỉ làm đúng phạm vi được giao. Không tự thêm tính năng.
- Xong mỗi bước: chạy `python manage.py check` và test, rồi nêu ngắn: đã làm gì, còn thiếu gì.
- Thiếu thông tin thì chọn mặc định hợp lý và ghi vào README, không hỏi lại.
