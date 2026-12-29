# Kịch bản demo PCZONE (7 phút)

## Chuẩn bị trước 10 phút

1. Mở Docker Desktop, rồi chạy `docker compose up -d --wait`, `python manage.py migrate`, `python manage.py seed_demo`, `python manage.py runserver`.
2. Kiểm tra máy có mạng (giao diện tải Tailwind từ CDN).
3. Mở hai cửa sổ riêng, vì mỗi cửa sổ chỉ giữ một phiên đăng nhập:
   - Cửa sổ khách (**ẩn danh**, để giỏ hàng trống): http://127.0.0.1:8000/, chưa đăng nhập
   - Cửa sổ admin (thường): http://127.0.0.1:8000/admin/, đăng nhập sẵn admin / admin123, để ở trang Tổng quan

## Kịch bản

| Thời gian | Thao tác | Lời nói gợi ý |
|---|---|---|
| **0:00 - 0:20** Giới thiệu | Cửa sổ khách, trang chủ | "PCZONE bán linh kiện, phụ kiện máy tính và thiết bị in, có trang lắp ráp PC tự kiểm tra tương thích." |
| **0:20 - 1:00** Tìm không dấu | Gõ `may in`, bấm Tìm: ra 4 máy in. Gõ tiếp `ban phim`: ra 2 bàn phím. | "Gõ không dấu vẫn tìm đúng. 'may in' không lẫn sang 'máy tính' vì hệ thống khớp theo đầu từ." |
| **1:00 - 1:30** Lọc | Ngay trên kết quả "ban phim": đổi sắp xếp sang **Giá thấp đến cao**, chọn hãng **Logitech**, bấm **Áp dụng**. Còn 1 sản phẩm. | "Tìm kiếm, danh mục, hãng, khoảng giá và sắp xếp kết hợp được với nhau." |
| **1:30 - 2:10** Chi tiết | Mở **Logitech G413**, chọn phiên bản **Silver**. Giá đổi từ 1.990.000đ sang 2.090.000đ, tồn từ 18 sang 9. Lướt nhanh qua bảng so sánh thông số và phần đánh giá. | "Giá, tồn kho và thông số thuộc về từng phiên bản." |
| **2:10 - 3:10** Giỏ và mã | Thêm vào giỏ. Sửa số lượng thành `50` để thấy báo "Chỉ còn 9". Nhập mã `pczone10`. | "Máy chủ kiểm tra tồn. Giảm 10% là 209.000đ, cộng 25.000đ phí vận chuyển, tổng 1.906.000đ." |
| **3:10 - 3:50** Đặt COD | **Tiến hành thanh toán**, điền thông tin, chọn COD, **Đặt hàng**. **Chép mã đơn.** | "Đặt hàng, trừ kho và lưu giá lúc mua nằm trong một giao dịch." |
| **3:50 - 4:20** Tra cứu | **Tra cứu đơn hàng**, nhập mã đơn và số điện thoại. | "Khách không cần tài khoản, nhưng phải có cả mã đơn và số điện thoại hoặc email." |
| **4:20 - 5:10** Admin | Cửa sổ admin, chỉ vào Dashboard ở trang Tổng quan. Vào **Đơn hàng**, mở đơn vừa đặt, đổi sang **Đã xác nhận**, Lưu lại. Về cửa sổ khách, tải lại trang: mốc mới đã có giờ. | "Admin chỉ thấy các trạng thái hợp lệ kế tiếp, không thể nhảy cóc." |
| **5:10 - 6:40** Lắp ráp PC | **Lắp ráp PC**, bấm **Cấu hình mẫu bị lỗi**: 5 lỗi. Đổi mainboard sang **MSI B650 TOMAHAWK** (còn 3 lỗi), nguồn sang **RMe 850W** (còn 2 lỗi), case sang **NZXT H5 Flow** (hết lỗi). **Thêm cả cấu hình vào giỏ.** | "Mỗi lỗi nói rõ lý do, ví dụ nguồn 650 W trong khi cần 770 W. Nút thêm vào giỏ chỉ bật khi hết lỗi, và máy chủ kiểm tra lại lần nữa." |
| **6:40 - 7:00** Kết | Dừng ở giỏ hàng 7 món | "Có test tự động, gồm cả trường hợp hai người cùng mua món cuối cùng." |

**Thông tin đặt hàng mẫu:** Nguyễn Văn A, 0912345678, `khach@example.com`, 1 Lê Lợi, Tuy Hòa.

**Nếu trễ giờ:** bỏ phần đổi sắp xếp và phần nhập số lượng 50.

**Nếu còn giờ:** tạo một **Phiếu nhập kho** trong admin (chọn nhà cung cấp, gõ `g413`, số lượng 10, đơn giá 1500000), lưu, rồi mở lại trang sản phẩm để thấy tồn tăng thêm 10. Hoặc đặt cả cấu hình bằng VNPay giả lập, chọn "Thất bại" rồi thanh toán lại "Thành công".

## Phần mở rộng (thêm khoảng 4 phút)

Dùng khi có 10 - 12 phút. Làm sau kịch bản chính, theo thứ tự.

| Thời lượng | Thao tác | Lời nói gợi ý |
|---|---|---|
| **1 phút** Tài khoản | Cửa sổ khách: **Đăng nhập** bằng khach@example.com / khach12345. Trang **Đơn hàng của tôi** có 3 đơn mẫu. | "Khách có tài khoản xem lại được lịch sử. Giỏ hàng đang có vẫn giữ nguyên sau khi đăng nhập." |
| **1 phút** Đánh giá | Mở **Logitech G413**, kéo xuống **Viết đánh giá**, chọn 5 sao, gửi. Mở **Keychron K2**: không có form đánh giá. | "Chỉ khách đã nhận hàng mới được đánh giá. Máy chủ kiểm tra lại, không chỉ ẩn form." |
| **1,5 phút** Chuyển khoản | Thêm một sản phẩm, **Thanh toán**: thông tin đã điền sẵn, có ngày dự kiến giao. Chọn **Chuyển khoản**, đặt hàng. Cửa sổ admin: **Đơn hàng**, tích đơn đó, chọn thao tác **Xác nhận đã nhận tiền chuyển khoản**, bấm **Đi đến**. Tải lại trang của khách. | "Đơn chưa nhận tiền thì admin không xác nhận được, chỉ hủy được." |
| **0,5 phút** Hóa đơn | Bấm **Xem và in phiếu bán hàng**, rồi **In hóa đơn**. | "Giá trên phiếu là giá lúc mua, đổi giá sau này không ảnh hưởng." |
| **1 phút** Giá vốn | Cửa sổ admin: **Bảng giá vốn**. Sửa giá vốn một dòng thành `2.000.000`: giá bán ra 2.440.000. Chọn 25%, **Tất cả**, **Áp dụng tỷ lệ hàng loạt**. Bấm **Bỏ thay đổi**. | "Tỷ lệ tăng theo mức giá vốn, sửa được từng dòng hoặc cả danh mục. Khách không thấy trang này." |
| **2 phút** Hóa đơn GTGT | **Đơn hàng**, bấm **+ Xuất hóa đơn** ở một đơn. Nhập tên người ký, ký bằng chuột, **Lưu bản nháp**, **Xác nhận phát hành**, **Xuất PDF**. | "Thuế được tách từ giá đã gồm VAT nên tổng khớp đơn hàng. Đã phát hành thì không sửa được, chỉ điều chỉnh hoặc thay thế." |

## Câu hỏi thường gặp

**Hóa đơn GTGT này có giá trị pháp lý không?**
Chưa. Đây là chứng từ nội bộ. Muốn hợp pháp phải đăng ký với cơ quan thuế, ký bằng chữ ký số và phát hành qua nhà cung cấp hóa đơn điện tử. Hệ thống đã có sẵn chỗ nối (`invoices/providers.py`).

**Vì sao tách Product và ProductVariant?**
Một sản phẩm có nhiều phiên bản khác nhau về giá, tồn kho và thông số, ví dụ RAM 8GB, 16GB, 32GB. Product giữ phần chung (tên, hãng, mô tả), ProductVariant là đơn vị thật sự được bán. Gộp chung thì phải lặp lại tên và mô tả cho từng phiên bản, và sửa một chỗ dễ quên chỗ khác.

**Chống bán vượt tồn thế nào?**
`place_order` chạy trong một transaction và khóa các dòng tồn kho bằng `SELECT ... FOR UPDATE`. Người đến sau phải chờ, rồi đọc được số tồn mới nhất. Các dòng luôn được khóa theo id tăng dần nên hai đơn không khóa chéo nhau. Ràng buộc CHECK tồn >= 0 là lớp chặn cuối. Test chạy hai luồng thật cùng mua món cuối cùng, chỉ một luồng thành công.

**Idempotency là gì, làm thế nào?**
Gửi cùng một yêu cầu nhiều lần chỉ có tác dụng một lần. Mỗi lần mở trang thanh toán, máy chủ tạo một khóa riêng. Nếu khách bấm hai lần hoặc mạng gửi lại, cặp (email, khóa) đã tồn tại nên hệ thống trả về đơn cũ. Ràng buộc UNIQUE trong CSDL bảo đảm điều này kể cả khi hai yêu cầu đến cùng lúc.

**Vì sao đặt ràng buộc CHECK trong CSDL khi code đã kiểm tra?**
Dữ liệu có thể bị sửa từ nhiều nơi: trang web, admin, lệnh SQL, hoặc code có lỗi. CHECK bảo vệ mọi đường ghi. Ví dụ: giá bán không vượt giá niêm yết, tổng đơn luôn bằng tạm tính trừ giảm giá cộng phí vận chuyển.

**Vì sao có services và selectors?**
Services chứa mọi nghiệp vụ ghi, selectors chỉ đọc, view chỉ nhận và trả dữ liệu. Nhờ vậy trang web và admin dùng chung một hàm đổi trạng thái, giao dịch nằm ở một chỗ, và có thể test nghiệp vụ mà không cần qua giao diện.

**VNPay có thật không?**
Không, đây là trang giả lập. Phần xử lý kết quả lặp là thật: đơn đã thanh toán thì các kết quả gửi lại không làm thay đổi.

**Người khác đoán được mã đơn thì có xem được đơn không?**
Không. Phải đăng nhập đúng tài khoản đã đặt, hoặc nhập cả mã đơn và số điện thoại/email. Trường hợp khác trả về 404, có test cho việc này.

**Đánh giá có phải của khách thật không?**
Đánh giá của "Khách demo" là dữ liệu mẫu. Đánh giá gửi qua trang web thì bắt buộc có đơn đã giao.

**Số liệu trên Dashboard có thật không?**
Cách tính là thật, đọc trực tiếp từ bảng đơn hàng. Đơn có mã bắt đầu bằng `DEMO` là đơn mẫu do `seed_demo` tạo để có dữ liệu 14 ngày. Đơn vừa đặt được cộng ngay vào số đơn; doanh thu chỉ tăng khi đơn đã thanh toán.
