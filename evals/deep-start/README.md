# G05 · Đo thời gian và chất lượng khi bấm Tìm nguồn khác
> [Ngày 22/12 · Tốc độ và cảnh báo khi chưa đủ căn cứ](TOC_DO_VA_CANH_BAO.md) · Đã so từng câu với bản sau PR #118 và tách riêng các lần cảnh báo khi danh sách vẫn có nguồn đúng.

## Sau khi gộp PR #118 ngày 21/12/2026

**Tìm nguồn khác vẫn tìm được đúng nguồn trong năm mục đầu ở 920/940 câu (97,87%).** Giữ nguyên 20 câu chưa tìm thấy. Danh sách tối đa năm mã ghi chú, kể cả thứ tự, trùng bản trước ở cả 1.000 câu. Tìm mặc định giữ nguyên cả 1.000 trang kết quả theo dấu kiểm tra toàn trang.

[Mã đã đo trên main](https://github.com/cavoixanh638/kho-tri-thuc/commit/e9733c010eefc67ea6b8a8f459844c663694b333) · [Số liệu tổng hợp](ket-qua-20261221.json) · [Đối chiếu lần trước](ket-qua-20261220.json) · [Kiểm tra sau khi gộp](https://github.com/cavoixanh638/kho-tri-thuc/actions/runs/50722281085)

| Vị trí của nguồn gốc | Tìm mặc định | Tìm sâu trước #118 | Tìm sâu sau #118 | Tìm thêm / mất so với lần trước |
| --- | ---: | ---: | ---: | ---: |
| Đầu tiên | 378/940 | 872/940 | 872/940 | 0 / 0 |
| Trong 3 mục đầu | 389/940 | 906/940 | 906/940 | 0 / 0 |
| Trong 5 mục đầu | 392/940 | 920/940 | 920/940 | 0 / 0 |

- So với tìm mặc định trên cùng phiên bản, tìm sâu giữ đủ 392 câu đã tìm được nguồn, thêm 528 câu.
- Có 19 câu mà tài liệu trả lời “Không”. Tìm sâu đưa đúng nguồn lên đầu ở 16 câu, vào ba mục đầu ở 18 câu và vào năm mục đầu ở cả 19 câu.
- Ở nhóm 60 câu đã chủ động rút nguồn, tìm sâu vẫn gợi ý cho cả 60 câu. Nhóm này nằm ngoài mẫu số 940. Tỷ lệ 97,87% đo khả năng đưa tài liệu gốc vào danh sách, chưa đo khả năng tự trả lời hay nhận biết kho thiếu bằng chứng.

### Thời gian chờ

| Thao tác | Lần trước | Sau #118 |
| --- | ---: | ---: |
| Lượt tìm sâu đầu tiên khi chưa có chỉ mục | 11 phút 19,4 giây | 10 phút 38,7 giây |
| Trung vị tìm sâu, 1.000 lượt | 4,89 giây | 6,00 giây |
| Mốc 95% tìm sâu | 10,40 giây | 11,86 giây |
| Trung vị tìm mặc định | 264 ms | 965 ms |
| Mốc 95% tìm mặc định | 317 ms | 1.583 ms |

Lượt đầu bao gồm nạp mô hình và tính véc-tơ cho cả 940 ghi chú. Trong 999 lượt tiếp theo, trung vị tìm sâu là 5,99 giây. Hai lần đo chạy ở hai thời điểm khác nhau. Chưa đủ dữ liệu để quy phần chậm hơn cho bản sửa. Muốn tách nguyên nhân, cần đo hai phiên bản luân phiên trên cùng máy với cùng tải và cùng trạng thái bộ nhớ đệm.

### Cách đối chiếu

Chạy trên Windows 11, Python 3.13.15 và PostgreSQL 18 tạm. Dùng [tiến trình G05](benchmark.py) của bản đã gộp, trong Windows AppContainer bị chặn mạng. Tiến trình chỉ có kết nối riêng đến cơ sở dữ liệu thử. Dùng 940 ghi chú, 658 đường dẫn và 1.000 câu hỏi gốc đã cố định. Dữ liệu chấm điểm được giữ riêng. Mỗi câu gọi tìm mặc định rồi gọi `SearchService.search` với `other_sources=True` và giới hạn năm nguồn. Cả 1.000 lượt đều dùng `deep_context`, không có lượt dùng phương án dự phòng. Không gọi API trả phí.

Lần này chỉ chạy cấu hình ứng dụng, từ đầu với thư mục đệm trống. Để kiểm tra lại, dùng lệnh có `--corpus` trong phần hướng dẫn bên dưới và lấy tệp `.default.jsonl` của cấu hình ứng dụng. Trường `button` trong tệp này là danh sách tìm sâu. Trường `default` là năm mục đầu của tìm mặc định. Lệnh đầy đủ còn chạy thêm cấu hình thí nghiệm `basic`. Dùng [cách chấm G05](protocol.py) để so cùng mã câu, nguồn được chấp nhận, thứ tự và `default_digest`. Tệp JSON công khai chứa số liệu tổng hợp cùng SHA-256 của dữ liệu và nhật ký đối chiếu.

Phép thử này đo dịch vụ tìm kiếm khi tự tạo chỉ mục ở lần bấm đầu. [Thử nghiệm đã tính trước và tìm theo từng phần của tệp](TIM_THEO_TUNG_PHAN.md) dùng dữ liệu riêng. Bộ 940 ghi chú văn bản chưa kiểm tra độ chính xác khi tìm trong những tệp dài nhiều trang.

## So sánh hai cấu hình ngày 19–20/12/2026

**Giữ cấu hình hiện tại.** Hai cấu hình cho cùng danh sách, đúng cùng thứ tự trong cả 1.000 câu. Thay mức tối ưu của ONNX Runtime sang `ORT_ENABLE_BASIC` chưa giúp mở lần đầu nhanh hơn. Thay đổi trong ứng dụng chỉ phục vụ đo khi bật chế độ thử. Không nạp mô hình khi khởi động và không thay tìm kiếm mặc định.

[Đối chiếu với QLVB theo từng câu](DOI_CHIEU_QLVB.md) cho biết người dùng tìm thêm và mất những nguồn nào khi chỉ xem một, ba hoặc năm mục. Phép đo G05 dưới đây so hai cấu hình của Kho Tri Thức.

### Đo ngoại tuyến trên 940 ghi chú ngày 19–20/12/2026

Đã chạy [mã tìm kiếm và công cụ tại dc9cdb4](https://github.com/cavoixanh638/kho-tri-thuc/commit/dc9cdb47c3744a724f2a67eafbc1b5530fde93cc) trên Windows 11 với PostgreSQL 18 tạm. Chạy lần lượt cấu hình mặc định rồi cấu hình thử. Mỗi cấu hình dùng một tiến trình mới và thư mục chỉ mục riêng, bắt đầu trống. Đo qua `SearchService` trong tiến trình tìm. Lượt thử này không bao gồm thời gian hiển thị trên trình duyệt hay mở từng ghi chú.

| Kết quả | Hiện tại | Thử nghiệm |
| --- | ---: | ---: |
| Đúng nguồn ở vị trí đầu | 872/940 | 872/940 |
| Có nguồn trong 3 vị trí đầu | 906/940 | 906/940 |
| Có nguồn trong 5 vị trí đầu | 920/940 | 920/940 |
| Câu có đáp án “Không” tìm được nguồn trong 5 vị trí đầu | 19/19 | 19/19 |
| Câu đã rút nguồn nhưng vẫn có gợi ý | 60/60 | 60/60 |
| Lượt tìm sâu đầu, gồm tạo chỉ mục | 11 phút 19,4 giây | 11 phút 25,9 giây |
| Trung vị tìm sâu trên 1.000 câu | 4,891 giây | 4,815 giây |
| Mốc 95% tìm sâu | 10,403 giây | 10,229 giây |
| Trung vị tìm mặc định | 264 ms | 263 ms |
| Bộ nhớ tối đa của tiến trình | 3,76 GiB | 3,53 GiB |

Trong 940 câu có tài liệu gốc, tìm mặc định đưa đúng nguồn vào năm vị trí đầu ở 392 câu. Tìm sâu giữ cả 392 câu và tìm thêm 528 câu. Còn 20 câu chưa tìm được. Không tăng hoặc mất câu nào so với [mốc 920/940](../vietnamese-journeys/public-fusion/TIM_SAU_NGOAI_TUYEN.md). Hai cấu hình cũng giữ nguyên toàn bộ trang kết quả mặc định ở 1.000/1.000 lượt. Khi so với bản ghi lịch sử, đối chiếu được danh sách năm mã đầu.

Với 60 câu chủ động rút tài liệu khỏi kho, tìm mặc định vẫn có gợi ý ở 9 câu, tìm sâu ở cả 60 câu. Tỷ lệ 97,87% chỉ đo khả năng tìm nguồn khi tài liệu còn trong kho. Người đọc cần mở tài liệu để xác nhận câu trả lời.

**Chi phí tạo chỉ mục lần đầu có thể lớn.** Trong phép thử này, bấm nút lần đầu trên 940 ghi chú phải chuẩn bị dữ liệu của cả tập. Ứng dụng có sẵn [lệnh chuẩn bị chỉ mục](../../apps/backend/search/management/commands/prepare_deep_index.py) cho trường hợp muốn chủ động thực hiện bước đó trước. Không tự chạy lệnh trên kho cá nhân, không chuyển việc này sang lúc mở ứng dụng. Toàn bộ phép đo dùng mô hình cục bộ, không gọi API trả phí.

## Tách chi phí ở lần mở đầu

Trên 12 ghi chú thử và một ghi chú của tài khoản khác, chạy hai tiến trình mới cho từng ô và đảo thứ tự hai cấu hình ở lượt sau. Mỗi tiến trình tìm lại cùng câu năm lần, đổi câu, đổi chủ sở hữu, sửa rồi xóa ghi chú. Không ghi thay đổi ra kho thật. Trường hợp thiếu mô hình đã quay về tìm theo từ khóa.

| Tình huống | Hiện tại | Thử nghiệm |
| --- | ---: | ---: |
| Chưa có chỉ mục, lần đầu | 8,638 giây | 9,457 giây |
| Đã có chỉ mục, lần đầu | 7,376 giây | 7,440 giây |
| Đã có chỉ mục, trung vị 10 lượt lặp | 489 ms | 441 ms |
| Khởi động tiến trình có chỉ mục, chưa nạp mô hình | 2,100 giây | 2,144 giây |

Khi đã có chỉ mục, ở cấu hình hiện tại, riêng bước nạp mô hình xếp hạng lại mất khoảng 2,81 giây, xác minh tệp mô hình 1,63 giây và tạo phiên suy luận cho bộ mã hóa 1,44 giây. Không bỏ bước xác minh để đổi lấy tốc độ. Số lần đo ít và tải máy có dao động. Phần tạo chỉ mục trên 12 mục không đại diện cho 940 ghi chú.

Lần đo 12 mục sử dụng bản máy chủ của `3bd0912` với phần chạy cô lập trên Windows trước khi bổ sung nhật ký từng câu. Mã máy chủ trùng với bản chạy 1.000 câu. [Bảng số đo, mã kiểm tra, thông tin bộ thử và chênh lệch](ket-qua-20261220.json) lưu riêng hai phép đo.

## Chạy lại

Dùng bản sao mã nguồn sạch, Python 3.13 trong môi trường ảo riêng có đủ phụ thuộc máy chủ, PostgreSQL 18 và bản mô hình có sẵn trên máy. Chọn thư mục tạm ở ổ đĩa cục bộ không đồng bộ. Không đặt dữ liệu cá nhân hay cấu hình dịch vụ thật trong thư mục thử. Chương trình không tải mô hình. Nếu thiếu hoặc sai mã kiểm tra, trạng thái là `NOT_RUN` và mã thoát là 2. Dùng đường dẫn đầu ra mới cho từng phép đo.

Trên Windows, trình chạy tạo một AppContainer tạm không có quyền mạng, kiểm tra rằng kết nối trực tiếp qua IPv4 và IPv6 bị chặn, chỉ cấp kênh riêng tới PostgreSQL tạm. Thời gian kiểm tra cách ly được tách khỏi thời gian khởi động. Trên hệ điều hành khác cần tự cô lập mạng ở cấp hệ điều hành và chỉ cho phép kết nối cục bộ. Bộ kiểm tra lệnh mạng ở Python chỉ là lớp bổ sung.

Từ thư mục gốc của repo, thay đường dẫn mẫu bằng vị trí các tệp thử. Xem [hướng dẫn tạo tập công khai](../vietnamese-journeys/public-fusion/TIM_SAU_NGOAI_TUYEN.md) để chuẩn bị trước dữ liệu.

```sh
python -m unittest discover -s evals/deep-start -v
python evals/deep-start/benchmark.py --pg-bin /path/to/postgresql/bin --fallback-only --processes 2 --repeats 2 --out tmp/g05-fallback.json
python evals/deep-start/benchmark.py --pg-bin /path/to/postgresql/bin --model-dir /models/bge-m3 --reranker-dir /models/bge-reranker-v2-m3 --processes 2 --repeats 5 --notes 12 --out tmp/g05-cold.json
python evals/deep-start/benchmark.py --pg-bin /path/to/postgresql/bin --model-dir /models/bge-m3 --reranker-dir /models/bge-reranker-v2-m3 --corpus /public-qa-1000/corpus.json --raw-dir /public-qa-1000/input --timeout 28800 --out tmp/g05-quality.json
```

Tiến trình tìm chỉ nhận ghi chú, đường dẫn nguồn, câu hỏi và bộ lọc. Đáp án ở tiến trình chấm. Lệnh cuối lưu riêng các lượt hoàn chỉnh vào hai tệp `.default.jsonl` và `.basic.jsonl` cạnh báo cáo. Nếu bị ngắt trước khi có báo cáo cuối, có thể chạy lại cùng lệnh, đúng mã nguồn và môi trường, để tiếp tục từ nhật ký khớp. Chỉ mục tạm sẽ được tạo lại. Lần đo công bố ở đây chạy đủ cả hai lượt từ đầu.

Để quay lui, ngừng chạy công cụ hoặc hoàn tác phần đo G05. Không có thay đổi dữ liệu, lược đồ, thiết lập Windows hay cấu hình mô hình cần hoàn nguyên.
