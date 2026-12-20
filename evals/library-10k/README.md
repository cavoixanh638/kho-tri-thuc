# G04 · Thư viện 10.000 mục

Mốc B · KT-104, KT-114, KT-122, KT-128 · GATE-03 · G2, G4. Đối chiếu [#90](https://github.com/cavoixanh638/kho-tri-thuc/issues/90), [J9 và khôi phục ở #89](https://github.com/cavoixanh638/kho-tri-thuc/pull/89), [profiler 3+3 ở #93](https://github.com/cavoixanh638/kho-tri-thuc/pull/93), [tối ưu tìm mã ở #94](https://github.com/cavoixanh638/kho-tri-thuc/pull/94) và [bàn giao #114](https://github.com/cavoixanh638/kho-tri-thuc/pull/114).

## Kết quả ngày 19/12/2026

Trước đây, khi mở trang cuối danh sách thư mục, cơ sở dữ liệu tính số ghi chú cho cả những thư mục ở các trang đã bỏ qua. Bản sửa lấy đúng danh sách mã thư mục cần hiển thị rồi mới đếm. Với 10.000 mục thử và 1.000 chủ đề, thời gian ở mốc 95% giảm từ khoảng 2,41 giây xuống 33,48 mili giây ở trang cuối.

Mốc so sánh là [main tại 49a5168](https://github.com/cavoixanh638/kho-tri-thuc/commit/49a516829be823e91eeb5835aba3349405f4a1de). Hai lần đo dùng cùng cách tạo dữ liệu trên Windows 11, PostgreSQL 18.4, Python 3.13.15 và Django 5.2.19. Mỗi dòng có 20 lượt sau lần mở đầu tiên cho từng phiên bản. Mốc 95% là giá trị thứ 19 khi xếp 20 lượt từ nhanh đến chậm.

| Trang | Trung vị cũ → mới (ms) | Mốc 95% cũ → mới (ms) |
| --- | ---: | ---: |
| Thư mục đầu | 211,67 → 14,90 | 275,43 → 20,93 |
| Thư mục giữa | 1062,36 → 13,66 | 1220,17 → 16,89 |
| Thư mục cuối | 2108,89 → 25,14 | 2406,83 → 33,48 |
| Toàn thư viện, đầu | 22,52 → 24,85 | 28,20 → 31,53 |
| Toàn thư viện, cuối | 56,86 → 30,49 | 69,25 → 39,11 |
| Lọc theo cây, đầu | 79,55 → 86,43 | 152,65 → 177,14 |
| Lọc theo cây, cuối | 161,44 → 90,00 | 269,16 → 111,75 |

[Toàn bộ 32 tình huống](so-do-20261219.csv) có số đo lượt đầu, tổng thời gian, số truy vấn, thời gian SQL, tải quan hệ, dựng tóm tắt, phản hồi và kế hoạch thực thi. Riêng trang thư mục cuối, câu lệnh đo bằng EXPLAIN giảm từ 84.558 xuống 1.799 lượt đọc bộ đệm. Trang đầu của danh sách ghi chú giữ nguyên truy vấn. Trên hai trang đầu có và không lọc theo cây, thời gian thực tế tăng nhẹ dù câu lệnh chính được giữ nguyên. Tải nền khác nhau giữa hai lần đo. Các con số phản ánh máy thử và dữ liệu văn bản này.

Đã đối chiếu 294 lượt lấy dữ liệu mỗi bản qua 12 kiểu danh sách. Mã SHA-256 của toàn bộ phản hồi trùng nhau, gồm thứ tự, số lượng, phân trang, ghi chú có nhiều vị trí và các trang kết thúc. Cả 37/37 câu tìm kiếm cho cùng kết quả. Sau khi chuẩn hóa chỉ mục, mốc 95% của từ hiếm là 11,10 → 11,57 ms, của mã là 13,02 → 11,78 ms và của cụm từ phổ biến là 448,23 → 442,11 ms. Không thay đổi thuật toán tìm kiếm.

Cả 37 bài kiểm thử Django liên quan đều đạt. Hai bài riêng với 10.000 mục và 1.000 thư mục dùng tối đa ba truy vấn cho mỗi lượt được đo. Tiếp tục theo dõi [vấn đề #90](https://github.com/cavoixanh638/kho-tri-thuc/issues/90) vì thử nghiệm chưa đo kho tệp thật.

## Chạy lại

Tạo cluster PostgreSQL thử trên loopback với cơ sở dữ liệu trống tên `kt_g04_benchmark`. Trong môi trường thử, đặt `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST=127.0.0.1`, `POSTGRES_PORT`, `DJANGO_SECRET_KEY` cho cluster này và `DJANGO_ALLOWED_HOSTS=127.0.0.1`. Dùng thư mục staging/cache/model riêng và môi trường không có cấu hình provider. Tạo lại cơ sở dữ liệu thử trước mỗi phiên đo.

Chạy các lệnh sau từ gốc repo bằng Python đã cài các phụ thuộc backend.

~~~powershell
python -B -X utf8 apps/backend/manage.py migrate --noinput
$env:G04_ISOLATED = 'YES'
python -B -X utf8 evals/library-10k/benchmark.py g04-results.json
~~~

Đối chứng dùng cùng hai tệp Python ở thư mục này để đo mã sản phẩm của từng SHA. Tùy chọn `--list-repetitions` và `--search-repetitions` thay số vòng. Chạy mặc định dùng 20 lượt ấm cho mỗi kịch bản phân trang và 3 lượt ấm cho mỗi câu tìm kiếm. Áp dụng cùng thiết lập cluster cho cả hai lần và chạy tuần tự. Kịch bản chuẩn hóa dữ liệu tổng hợp bằng VACUUM (ANALYZE) ngay sau khi nạp.

## Phương pháp

- Fixture xác định trước 10.000 mục văn bản hoạt động của một chủ, 1.000 chủ đề, 1 mục của chủ khác và 1 mục đã xóa. Mục chủ khác được cố tình gắn với nhánh nội bộ. Fixture có thư mục lớn, thư mục lưu trữ, ghi chú chỉ có home, shortcut, cha–con, dấu thời gian trùng nhau, nguồn, tệp và nội dung trích giả.
- Đo API danh sách và Explorer bằng Django Client có phiên đăng nhập, bắt đầu trước GET và kết thúc sau khi tạo phản hồi. Cột SQL gồm thời gian driver thực thi mọi câu lệnh, bao gồm SQL trong prefetch. Cột prefetch đo cả tải, dựng và gán quan hệ. Phần dựng phản hồi bằng tổng thời gian gọi hàm tóm tắt và tạo JSON trong Django Ninja. Tổng còn bao gồm tạo kết nối, xác thực, dựng đối tượng ORM, xử lý bộ lọc và middleware. Các cột có phần lồng nhau nên không cộng để suy ra tổng.
- Mỗi kịch bản có một lượt đầu sau khi đóng kết nối DB và 20 lượt ấm được chạy xen kẽ theo thứ tự giả ngẫu nhiên cố định. Lượt đầu có thể dùng cache PostgreSQL và hệ điều hành đã nóng từ quá trình tạo fixture. Báo trung vị và P95 theo mẫu thứ ceil(0,95 × n) khi sắp tăng dần.
- SearchService gọi trực tiếp ở chế độ mặc định, giới hạn 5, với 12 mã, 12 cụm phổ biến, 12 từ hiếm và 1 đối chứng quyền. Mỗi kịch bản chạy EXPLAIN ANALYZE BUFFERS một lần sau lượt đo cho câu SELECT danh mục có thời gian thực thi cao nhất. Kế hoạch tìm kiếm lấy một đại diện mỗi nhóm dương.
- Đối chiếu toàn bộ các trang với danh sách UUID và thư mục dựng từ fixture, gồm thứ tự, số dòng, con trỏ, trang rỗng cuối luồng và số mục trực tiếp. So SHA-256 của toàn bộ JSON trước và sau để đối chiếu cả trường tóm tắt, nguồn, tài sản, phân loại, shortcut, số con và dữ liệu phân trang. Với SearchService, đối chiếu thứ tự và hash toàn bộ kết quả gồm bằng chứng và con trỏ.


## Đối chiếu kết quả

Lưu báo cáo của hai phiên thử thành `g04-before.json` và `g04-after.json`. So SHA-256 của nội dung phản hồi, kết quả từng câu SearchService và số dòng đã đi qua bằng các lệnh sau.

~~~powershell
$before = Get-Content -Raw g04-before.json | ConvertFrom-Json -AsHashtable
$after = Get-Content -Raw g04-after.json | ConvertFrom-Json -AsHashtable
if (-not $before.verification -or -not $after.verification) {
    throw 'Phiên đo chưa hoàn tất'
}
if ($before.verification.payload_sha256 -ne $after.verification.payload_sha256) {
    throw 'Kết quả phân trang thay đổi'
}
if ($before.search.cases.Count -ne $after.search.cases.Count) {
    throw 'Số câu tìm kiếm thay đổi'
}
foreach ($query in $before.search.cases.Keys) {
    if ($before.search.cases[$query].payload_sha256 -ne $after.search.cases[$query].payload_sha256) {
        throw "Kết quả tìm kiếm thay đổi cho $query"
    }
}
~~~

Báo cáo JSON đã đầy đủ có các nhóm `list`, `search` và `verification`. Các cờ `INCOMPLETE` được ghi khi mới xong phần đo danh sách.


## Thay đổi phía máy chủ

- `GET /api/v1/items` giữ truy vấn của trang đầu. Từ offset dương, truy vấn con lấy ID theo bộ lọc và thứ tự `saved_at DESC, id ASC`, kể cả dòng nhìn trước. Truy vấn ngoài chỉ dựng phần trích và trạng thái phân nhóm cho các ID đó, rồi trả theo cùng thứ tự. Cả hai phần chạy trong một câu SQL.
- `GET /api/v1/explorer/children` lấy ID của lát thư mục trước khi tính số ghi chú trực tiếp. Hai nhánh đếm cộng số ghi chú có home là thư mục và số membership có home khác hoặc rỗng. Tách hai nhánh cho phép dùng chỉ mục hiện có và giữ quy tắc đếm một lần. Trang vẫn có thư mục trước, ghi chú sau.
- Quay lui bằng cách hoàn tác hai thay đổi truy vấn. Lược đồ và hợp đồng API giữ nguyên.

## Lượt chẩn đoán trước khi chuẩn hóa GIN

Lượt chỉ chạy ANALYZE ngay sau khi nạp cho thấy từ hiếm có P95 11,16 → 1.013,97 ms và đối chứng quyền 9,85 → 845,76 ms giữa bản gốc và bản thử đầu. Với `xylophon`, kế hoạch mất 1,284 → 775,612 ms. PostgreSQL chuyển nhánh `fts_first_page` từ bitmap dùng `kt_item_fts_gin` sang quét `catalog_item` với 771,23 ms. Ở câu mã đại diện, riêng lượt đọc GIN cho nhánh FTS tăng từ 3 lên 387 buffer hits. Thứ tự và bằng chứng kết quả trùng ở 37 câu.

Thời gian giữa lúc nạp và khi chạy search giữa hai bản khác nhau vì lượt đo danh sách cũ lâu hơn. Các dấu hiệu trên phù hợp với GIN còn mục chờ và kế hoạch nhạy với trạng thái của chỉ mục. PostgreSQL dồn các mục chờ vào cấu trúc GIN chính khi VACUUM. Bộ đo chính chuẩn hóa bằng VACUUM (ANALYZE) trên hai cluster thử trước khi bắt đầu. [Tài liệu PostgreSQL 18](https://www.postgresql.org/docs/18/sql-vacuum.html#SQL-VACUUM-NOTES)
