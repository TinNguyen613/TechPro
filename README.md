# PCZONE (bản demo)

Web bán linh kiện, phụ kiện máy tính và thiết bị in, có trang lắp ráp PC kiểm tra tương thích.
Django 5.2, Django Template + Tailwind (CDN), PostgreSQL 16 chạy bằng Docker.

Kịch bản trình bày 7 phút: [DEMO.md](DEMO.md).

## Cài đặt lần đầu (Windows, PowerShell)

Cần Python 3.12 trở lên và Docker Desktop đang mở. Đặt dự án ở đường dẫn ngắn, ví dụ `D:\techpro`,
vì đường dẫn quá dài có thể làm `pip` cài lỗi trên Windows.

```powershell
python -m venv .venv
```

```powershell
.\.venv\Scripts\Activate.ps1
```

```powershell
pip install -r requirements.txt
```

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Nếu PowerShell chặn `Activate.ps1`, chạy `Set-ExecutionPolicy -Scope Process RemoteSigned` rồi thử lại.

## Chạy

```powershell
docker compose up -d --wait
```

```powershell
python manage.py migrate
```

```powershell
python manage.py seed_demo
```

```powershell
python manage.py runserver
```

- Trang bán hàng: http://127.0.0.1:8000/
- Trang quản trị: http://127.0.0.1:8000/admin/ (admin / admin123, chỉ dùng cho demo)
- Hóa đơn GTGT: http://127.0.0.1:8000/quan-ly/hoa-don/ và bảng giá vốn: http://127.0.0.1:8000/quan-ly/bang-gia/ (cũng có trên đầu trang quản trị)
- Khách hàng mẫu: khach@example.com / khach12345, có sẵn 3 đơn. Muốn dùng khách và admin cùng lúc thì mở ở hai trình duyệt (hoặc một cửa sổ thường, một cửa sổ ẩn danh), vì mỗi trình duyệt chỉ giữ một phiên đăng nhập.

## Kiểm tra

```powershell
python manage.py check
```

```powershell
python manage.py test
```

Kiểm thử với số lượng lớn (tự sinh đến 10.000 sản phẩm hoặc hơn trong CSDL riêng) và kiểm thử tải: xem [testing/README.md](testing/README.md).

## Đưa dữ liệu về ban đầu

`python manage.py seed_demo` đặt lại giá bán, tồn kho, mã giảm giá và mật khẩu admin (giá vốn và thông tin đơn vị bán đã nhập thì giữ nguyên), rồi thêm đơn mẫu cho 14 ngày gần nhất nếu còn thiếu; tài khoản khách mẫu và đánh giá mẫu cũng về ban đầu. Đơn hàng và phiếu nhập cũ được giữ nguyên.

Muốn xóa sạch cả đơn hàng, chạy lệnh dưới đây rồi làm lại phần "Chạy". Lệnh này xóa toàn bộ dữ liệu của bản demo.

```powershell
docker compose down -v
```

## Khi gặp lỗi

| Hiện tượng | Cách xử lý |
|---|---|
| Docker báo cổng 5432 đã được dùng | Đổi `POSTGRES_PORT` trong `.env` (ví dụ 5434), chạy lại `docker compose up -d --wait` |
| `connection refused` khi migrate hoặc mở trang | Mở Docker Desktop, chạy lại `docker compose up -d --wait` |
| Trang hiện chữ thô, không có màu | Máy mất mạng nên không tải được Tailwind từ CDN |
| Cổng 8000 đã được dùng | `python manage.py runserver 8001` |

## Cấu trúc

| Thư mục | Nội dung |
|---|---|
| `catalog` | Danh mục, hãng, sản phẩm, phiên bản, tìm kiếm, lệnh `seed_demo` |
| `cart` | Giỏ hàng theo session |
| `orders` | Đặt hàng, trạng thái, VNPay giả lập, tra cứu, `pricing.calculate` |
| `pcbuild` | Lắp ráp PC và các luật tương thích |
| `inventory` | Nhà cung cấp, phiếu nhập kho |
| `accounts` | Đăng ký, đăng nhập, lịch sử đơn hàng |
| `reviews` | Đánh giá sản phẩm |
| `pricing` | Giá vốn, tỷ lệ tăng, bảng giá nội bộ |
| `invoices` | Hóa đơn GTGT: lập, ký xác nhận, phát hành, PDF, XML, trang của khách |
| `testing` | Kiểm thử dữ liệu lớn và kiểm thử tải, tách khỏi website |

Dashboard là trang chủ admin: số liệu ở `orders/selectors.py`, tọa độ biểu đồ ở `orders/charts.py`, giao diện ở `templates/admin/dashboard.html`.

Trong mỗi app, `services.py` chứa mọi thao tác ghi, `selectors.py` chỉ đọc, `views.py` chỉ nhận và trả dữ liệu.

## Quy ước đã chọn

**Dữ liệu và giao diện**
- Tên hiển thị là "PCZONE"; gói mã, CSDL và container vẫn mang tên cũ `techpro` để giữ dữ liệu đang có. Giá trong dữ liệu demo chỉ để minh họa.
- Ảnh sản phẩm nằm ở `catalog/static/catalog/products/`, đặt tên theo slug (ví dụ `logitech-g413.webp`; nhận cả `.jpg`, `.png`). Chép file vào là web tự dùng; sản phẩm chưa có ảnh hiện hình minh họa SVG theo danh mục.
- Nối Cloudinary: điền các dòng `CLOUDINARY_...` trong `.env`, chạy `python manage.py upload_images`, rồi khởi động lại web. Thêm hoặc đổi ảnh thì chạy lại lệnh. Ảnh trong máy vẫn được giữ và tự thay thế khi mất mạng.
- Logo, ảnh PC ở trang chủ, ảnh danh mục và ảnh của 7 sản phẩm (Ryzen 5 5600, RTX 4090, NV2, 990 PRO, Q300L, NR200P, Dell UltraSharp) cắt từ hình thiết kế, chỉ gần giống sản phẩm thật.
- Giao diện khách hàng dùng nền tối, màu nhấn xanh chanh; trang quản trị và các phiếu in giữ nền sáng. Màu đặt theo công dụng trong `templates/_theme.html` và `templates/_light_colors.html`.
- Nhãn "Bán chạy" ở trang chủ dành cho 10 sản phẩm bán nhiều nhất theo đơn chưa hủy, tính cả đơn mẫu `DEMO`. Số sao lấy từ đánh giá đang hiển thị.
- Sản phẩm yêu thích lưu trong session (tối đa 100), không cần tài khoản; đăng xuất hoặc đổi trình duyệt thì mất.
- Các ảnh còn lại lấy từ website của hãng và nhà bán lẻ, chỉ dùng cho demo và báo cáo; cần xin phép trước khi đưa web lên công khai.
- "Tên A-Z" sắp theo bảng chữ cái tiếng Việt, dùng quy tắc `vi-x-icu` có sẵn trong PostgreSQL.
- Thẻ sản phẩm hiện phiên bản rẻ nhất còn hàng trong khoảng giá đang lọc.
- Sản phẩm, phiên bản, đơn hàng và mã giảm giá không xóa được trong admin; ngừng bán bằng cách bỏ chọn "đang bán".

**Giỏ hàng và giá**
- Phí vận chuyển cố định: Miền Bắc 40.000đ, Miền Trung 25.000đ (mặc định), Miền Nam 35.000đ.
- Mỗi giỏ dùng một mã giảm giá; mã giảm trên tạm tính, không giảm phí vận chuyển.
- Thêm vào giỏ chỉ kiểm tra tồn, chưa giữ hàng; tồn chỉ bị trừ khi đặt hàng.
- Giỏ lưu trong CSDL, session chỉ giữ mã giỏ, nhờ vậy ràng buộc số lượng 1..99 nằm ở CSDL.

**Tài khoản khách hàng**
- Khách vẫn mua được không cần tài khoản. Đăng nhập thì đơn được lưu vào lịch sử và form thanh toán điền sẵn theo đơn gần nhất.
- Đơn mua khi chưa đăng nhập không tự gộp vào tài khoản dù trùng email, vì email chưa được xác minh; dùng trang tra cứu để xem.
- Đăng nhập giữ nguyên giỏ hàng, đăng xuất thì xóa giỏ. Chưa có quên mật khẩu vì bản demo không gửi email.

**Đánh giá sản phẩm**
- Chỉ khách đăng nhập và đã nhận sản phẩm mới được đánh giá; mỗi khách một đánh giá cho mỗi sản phẩm, gửi lại là sửa.
- Đánh giá của "Khách demo" là dữ liệu mẫu do `seed_demo` tạo, không gắn với đơn hàng. Admin chỉ ẩn được đánh giá, không sửa hay xóa.

**Dashboard**
- Tính 7 ngày gần nhất, kể cả hôm nay, so với 7 ngày trước đó. Không tính đơn đã hủy.
- Doanh thu là tổng tiền (gồm phí vận chuyển) của đơn đã thanh toán, tính theo ngày đặt. Khách hàng đếm theo email.
- Đơn mẫu có mã bắt đầu bằng `DEMO`, là số liệu giả để biểu đồ có dữ liệu; chúng không trừ tồn kho.

**Nhập kho**
- Lưu phiếu nhập là cộng tồn ngay. Phiếu đã lưu chỉ xem được, không sửa và không xóa.
- Giá nhập chỉ lưu trên phiếu, không tự đổi giá bán và không tự ghi vào bảng giá vốn.

**Đơn hàng**
- Đơn chỉ hủy được khi đang chờ xác nhận hoặc đã xác nhận; hủy thì hoàn kho.
- Chuyển khoản là giả lập: khách thấy số tài khoản mẫu, admin chọn đơn rồi chạy thao tác "Xác nhận đã nhận tiền chuyển khoản".
- Ngày dự kiến giao tính từ ngày đặt: Miền Trung 1-2 ngày, Miền Nam 2-4, Miền Bắc 3-5. Chỉ hiện khi đơn không còn chờ thanh toán.
- Trang in là phiếu bán hàng, không phải hóa đơn giá trị gia tăng.
- Đơn VNPay hoặc chuyển khoản chưa thanh toán thì admin chỉ hủy được, không xác nhận được. Thanh toán thất bại có thể thử lại.
- Đơn COD tự chuyển sang "Đã thanh toán" khi giao xong. Hủy đơn đã trả trước không có bước hoàn tiền.
- Trang đơn hàng chỉ mở được khi đăng nhập đúng tài khoản đã đặt, hoặc từ trình duyệt đã đặt đơn hoặc đã tra cứu đúng mã đơn kèm số điện thoại/email.

**Giá vốn và tỷ lệ tăng**
- Mặc định: dưới 1 triệu tăng 20%, từ 1 đến 5 triệu (kể cả hai mốc) tăng 22%, trên 5 triệu tăng 25%. Sửa mốc và tỷ lệ ở "Cấu hình tỷ lệ tăng giá". Ô tỷ lệ để trống thì dùng mặc định.
- Giá bán = giá vốn x (1 + tỷ lệ/100), làm tròn đến đồng (nửa đồng làm tròn lên). Tiền dùng `DecimalField`, không dùng float. Giá này chưa gồm VAT.
- Lưu bảng giá không đổi giá trên web. Nút "Lưu và áp giá lên web" mới đổi, cho các dòng đã chọn, và cộng thêm VAT; giá niêm yết được nâng theo nếu thấp hơn.
- Mỗi dòng đơn hàng mới lưu lại giá vốn và tỷ lệ lúc mua. Đơn cũ không có số này nên hóa đơn dùng bảng giá lúc lập.
- Giá vốn và thuế suất 10% trong dữ liệu demo là số giả, tính ngược từ giá bán. Phải kiểm tra thuế suất thật của từng mặt hàng.

**Hóa đơn GTGT**
- Đây là chứng từ nội bộ, chưa có giá trị pháp lý: chưa có ký hiệu, số, mã của cơ quan thuế. Chữ ký vẽ tay chỉ là xác nhận nội bộ, không phải chữ ký số.
- Giá trên web được hiểu là đã gồm VAT. Khi lập từ đơn hàng, thuế được tách ra khỏi giá nên tổng hóa đơn bằng đúng tổng đơn. Vì phải làm tròn, tiền thuế một dòng có thể lệch 1đ so với giá tính thuế x thuế suất. Bỏ chọn "đã gồm VAT" thì thuế được cộng thêm.
- Chiết khấu chia theo giá trị từng dòng, kể cả dòng phí vận chuyển, vì mỗi dòng có thể khác thuế suất.
- Vòng đời: Bản nháp, Chờ phát hành, Đã phát hành. Chỉ sửa được bản nháp, chỉ hủy được khi chưa phát hành. Đã phát hành thì lập hóa đơn điều chỉnh (chỉ ghi phần chênh lệch, số lượng âm là giảm) hoặc thay thế; hóa đơn gốc chuyển sang Điều chỉnh hoặc Thay thế.
- Mỗi đơn hàng có một hóa đơn gốc, trừ khi hóa đơn cũ đã hủy.
- Quyền: nhóm "Nhân viên hóa đơn" (tạo sẵn khi migrate) lập và sửa bản nháp, xem hóa đơn. Muốn dùng thì tạo tài khoản, bật "nhân viên" và thêm vào nhóm. Phát hành, hủy, điều chỉnh, xem giá vốn cần quyền riêng, admin có sẵn. Khách chỉ xem hóa đơn đã phát hành của đơn mình.
- PDF dùng phông Arial của Windows (hoặc DejaVu Sans trên Linux). Máy khác thì đặt `INVOICE_FONTS` trong `settings.py`.
- Nối nhà cung cấp hóa đơn điện tử: viết một lớp có hàm `issue` theo `invoices/providers.py` rồi đặt `INVOICE_PROVIDER` trong `.env`. File XML tải về chưa ký, chỉ để tham khảo cấu trúc; tên thẻ phải đối chiếu phụ lục Quyết định 1233/QĐ-CT.

**Lắp ráp PC**
- Cần chọn đủ 7 linh kiện, mỗi loại một món. Còn lỗi tương thích hoặc hết hàng thì chưa thêm vào giỏ được.
- Công suất nguồn tối thiểu = (TDP CPU + TDP GPU) x 1,3 + 100 W. Linh kiện thiếu thông số được báo là chưa đạt.
