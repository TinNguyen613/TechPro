# Hệ thống kiểm thử PCZONE

Hai chức năng: **kiểm thử dữ liệu** (đúng hay sai) và **kiểm thử tải** (nhanh hay chậm).
Cùng một bộ kịch bản chạy được từ 5 đến 200.000 sản phẩm; chỉ đổi con số.

## Cài đặt

Docker Desktop đang mở, đã làm phần "Cài đặt lần đầu" trong README chính.

```powershell
pip install -r requirements-test.txt
```

## Chạy

Kiểm thử dữ liệu với 10.000 sản phẩm (tự sinh dữ liệu, không cần chuẩn bị gì):

```powershell
python -m testing data --size 10000
```

Nhiều mức trong một lần:

```powershell
python -m testing data --size 5 10 100 1000 10000
```

Kiểm thử tải đầy đủ (100, 1.000, 5.000, 10.000 sản phẩm x 1, 10, 25, 50, 100 người dùng):

```powershell
python -m testing load
```

Kiểm thử tải nhanh:

```powershell
python -m testing load --size 1000 --users 10 50
```

| Tùy chọn | Ý nghĩa |
|---|---|
| `--size` | Số sản phẩm, một hoặc nhiều số bất kỳ từ 5 đến 200.000 |
| `--seed` | Cùng seed và cùng số lượng thì ra đúng bộ dữ liệu cũ. Mặc định 20261229 |
| `--jobs` | (data) số mức chạy cùng lúc, mặc định 2 |
| `--coverage` | (data) đo thêm độ bao phủ mã của `catalog` |
| `--only` | (data) chỉ chạy vài test, ví dụ `--only search`. Báo cáo sẽ ghi "chưa đủ căn cứ" |
| `--users`, `--seconds` | (load) số người dùng mô phỏng, thời gian mỗi mức |

Lệnh trả mã 0 khi đạt, 1 khi không đạt hoặc chưa đủ căn cứ.

## Đọc báo cáo

Mỗi lần chạy có một thư mục trong `testing/reports/runs/` gồm `report.html`, `report.json`, `report.csv`.
Mở `testing/reports/index.html` để xem lịch sử và so sánh giữa các phiên bản mã.
Các báo cáo chỉ nằm trên máy này, không đưa lên Git.

| Kết luận | Nghĩa là |
|---|---|
| ĐẠT | Đủ mọi nhóm kiểm tra, không lỗi, không bỏ qua, CSDL thật không đổi |
| KHÔNG ĐẠT | Có lỗi, hoặc có mức tải vượt ngưỡng |
| CHƯA ĐỦ CĂN CỨ | Thiếu nhóm, có test bị bỏ qua, dữ liệu kiểm thử hỏng, hoặc không đọc được CSDL thật |

Cột "Lỗi thuộc về" tách ba trường hợp: **Ứng dụng** (web trả kết quả khác bộ tham chiếu),
**Dữ liệu kiểm thử** (dữ liệu sinh hoặc nạp sai, chưa nói được gì về web), và **Cần xem lại** (lỗi khác).

P95 = 300 ms nghĩa là 95% yêu cầu xong trong 300 ms. Hãy nhìn P95 và P99 thay vì trung bình.
Cột "Ít mẫu" ghi "có" khi mức đó có dưới 100 yêu cầu: P99 lúc đó gần như chỉ là yêu cầu chậm nhất.

"mã web" trong cột Phiên bản là dấu vân tay các file `.py` và `.html` của website. Nhờ vậy phân biệt được hai phiên bản dù chưa commit.

## Vì sao tin được kết quả

1. **Kết quả đúng được tính độc lập.** `data_testing/reference.py` tính từ các bản ghi đã sinh, không gọi CSDL hay mã của web.
2. **So toàn bộ, không lấy mẫu.** `compare.py` đối chiếu số lượng, trùng, thiếu, thừa, nội dung và thứ tự của mọi bản ghi. Phân trang mở mọi trang qua HTTP rồi ghép lại.
3. **Bộ kiểm thử tự bị kiểm thử.** `test_self_check.py` cố ý làm hỏng web hoặc dữ liệu, kể cả đổi đúng một giá trong cả bộ. Không phát hiện được thì báo lỗi.
4. **Lặp lại được.** Báo cáo ghi seed và dấu vân tay của bộ dữ liệu.
5. **Kiểm thử tải cũng kiểm tra nội dung.** Trang trả về nhanh nhưng sai số lượng hoặc sai sản phẩm bị tính là lỗi.

## An toàn

- Chỉ ghi vào CSDL có tên bắt đầu bằng `pczone_qa` (hoặc `test_pczone_qa`), tự tạo và tự xóa. Tên khác thì từ chối.
- Chỉ chạy với CSDL và web trên máy này.
- CSDL thật chỉ được đọc: báo cáo so mã nội dung mọi bảng trước và sau khi chạy (trừ phiên đăng nhập).
- Dữ liệu sai chỉ nằm trong bộ nhớ hoặc trong giao dịch bị hủy, không được lưu.

## Cấu trúc

| Nơi | Nội dung |
|---|---|
| `config.py` | Các mức, ngưỡng đạt, seed mặc định |
| `settings.py`, `safety.py` | CSDL riêng và các chốt an toàn |
| `factories/` | Sinh danh mục, sản phẩm, 11 loại dữ liệu sai; nạp vào CSDL |
| `data_testing/` | Bộ tham chiếu, phép so sánh, các test |
| `performance/` | Kịch bản Locust, máy chủ thử, đo CPU/RAM, phân tích truy vấn |
| `reports/` | Ghi HTML, JSON, CSV và lịch sử |

Thêm một kiểm tra: viết hàm trong `checks.py` dùng `reference.cards(...)` làm kết quả đúng, gọi nó từ một test có
`@pytest.mark.case(...)`, rồi thêm một cách làm hỏng tương ứng vào `BREAKS`.

`python manage.py test` vẫn chạy bộ test cũ như trước và không cần các thư viện ở đây.

## Kết quả đo ngày 29/12/2026

Máy AMD Ryzen 5 7235HS, RAM 16 GB. Web chạy bằng waitress: 1 tiến trình, 8 luồng, `DEBUG` tắt. Web, database và bộ
tạo tải chung một máy. Seed 20261229. Số đo thay đổi theo máy; hãy chạy lại trên máy của bạn.

**Lỗi tìm ra.** "Tên A-Z" xếp theo mã ký tự nên "Zalman" đứng trước "Áo". Với 5 và 10 sản phẩm mọi test
đều đạt; từ 100 sản phẩm lỗi mới lộ. Đã sửa bằng quy tắc sắp xếp tiếng Việt (`vi-x-icu`) của PostgreSQL.

**P95 (ms), trước → sau khi tối ưu.** Không có yêu cầu nào lỗi ở cả hai lần.

| Sản phẩm | 1 người | 10 người | 25 người | 50 người | 100 người |
|---|---|---|---|---|---|
| 100 | 119 → 78 | 360 → 220 | 810 → 440 | 1.500 → 900 | 3.300 → 2.500 |
| 1.000 | 360 → 108 | 360 → 230 | 760 → 530 | 1.900 → 1.200 | 3.900 → 2.400 |
| 5.000 | 696 → 230 | 670 → 210 | 1.700 → 550 | 3.400 → 870 | 7.500 → 2.200 |
| 10.000 | 1.700 → 260 | 3.600 → 370 | 6.200 → 520 | 12.000 → 1.300 | 22.000 → 3.500 |

Nguyên nhân chậm và cách sửa:

- Truy vấn danh sách tìm lại cùng một phiên bản nhiều lần cho mỗi sản phẩm. Nay chọn phiên bản một lần rồi nối bảng:
  757 ms còn 94 ms với 10.000 sản phẩm, kết quả không đổi.
- Trang danh sách in link cho cả 775 trang. Nay chỉ in trang đầu, trang cuối và các trang kề.
- Không có N+1: mỗi trang chạy 3 đến 7 truy vấn, bằng nhau ở mọi mức dữ liệu. Chưa thêm index hay cache vì số liệu chưa đòi hỏi.

**Còn vượt ngưỡng 1.000 ms** ở 100 người dùng (mọi mức dữ liệu) và ở 50 người dùng với 1.000 và 10.000 sản phẩm.
Ở mức 100 đến 5.000 sản phẩm, một tiến trình Python đã dùng hết một nhân CPU; ở mức 10.000 thì database cũng là phần nặng.
Khi triển khai thật nên chạy nhiều tiến trình web và đặt `CONN_MAX_AGE` (không dùng với `runserver`).

## Hạn chế

- Website không có API sản phẩm nên không đo API danh sách và API chi tiết.
- Mỗi mức tải chỉ 12 giây; mức 1 người dùng có khoảng 10 yêu cầu nên P95 và P99 chỉ để tham khảo. Muốn chắc hơn thì tăng `--seconds`.
- Chỉ đo các trang xem hàng, chưa đo giỏ hàng, đặt hàng và đăng nhập.
- Đã chạy đủ mọi nhóm đến 10.000 sản phẩm. Mức 50.000 đã chạy phần toàn vẹn, tìm kiếm, lọc, sắp xếp (19/19 đạt), chưa mở từng trang. Mức 100.000 chưa chạy.
- Tên rỗng và SKU rỗng chỉ bị form chặn, CSDL không chặn. Mã nào ghi thẳng vào CSDL có thể để lọt.
- Dữ liệu sinh không có ảnh sản phẩm, nên chưa đo thời gian tải ảnh.
