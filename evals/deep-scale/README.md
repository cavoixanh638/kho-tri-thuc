# Đo tìm kiếm cosine trên 10.000 ghi chú

So quét chính xác bằng NumPy, quét chính xác bằng pgvector và tìm gần đúng bằng HNSW trên cùng véc-tơ. Mỗi ghi chú có một véc-tơ. Tạo chỉ mục một lần với m=16 và ef_construction=64, sau đó đo riêng ef_search 20, 40, 80 và 160.

## Kết quả ngày 21/12/2026

**Giữ cách quét trực tiếp bằng NumPy trong ứng dụng.** Khi dò đủ rộng để giữ nguyên 407 câu có nguồn đúng trong năm kết quả đầu, HNSW mất 1,55 ms ở trung vị. NumPy mất 1,42 ms. Mức dò 80 nhanh hơn nhưng làm rơi một nguồn đúng và không tìm thêm nguồn nào trong năm vị trí đầu.

[Toàn bộ số đo](ket-qua-20261221.json) · [Mã đo](benchmark.py) · [Cách thử tính trước véc-tơ và tìm theo từng phần](../deep-start/TIM_THEO_TUNG_PHAN.md)

| Cách lấy 5 nguồn | Tìm đúng ở vị trí đầu / 500 | Trong 5 mục / 500 | Thêm / mất trong 5 mục so với NumPy | Trùng 5 láng giềng gần nhất | Trung vị | Mốc 95% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| NumPy quét đủ | 330 | 407 | 0 / 0 | 100% | 1,42 ms | 2,43 ms |
| PostgreSQL quét đủ | 330 | 407 | 0 / 0 | 100% | 23,44 ms | 30,86 ms |
| HNSW, ef_search = 20 | 320 | 395 | 0 / 12 | 96,00% | 0,70 ms | 1,08 ms |
| HNSW, ef_search = 40 | 327 | 403 | 0 / 4 | 98,36% | 0,79 ms | 1,26 ms |
| HNSW, ef_search = 80 | 330 | 406 | 0 / 1 | 99,24% | 1,05 ms | 1,75 ms |
| HNSW, ef_search = 160 | 330 | 407 | 0 / 0 | 99,68% | 1,55 ms | 2,58 ms |

Mỗi câu có một nguồn gốc theo cặp hỏi đáp. Hai cách quét đủ trùng nguồn đầu và tập năm nguồn trên cả 500 câu. Ở mức 80, số câu đúng đầu bảng bằng nhau nhưng có một câu mới đúng và một câu từng đúng bị mất. Mức 160 giữ nguyên các câu đúng ở cả hai mốc dù còn khác 8 trong 2.500 vị trí khi so theo tập láng giềng. **99,68% là độ trùng tập láng giềng.** Tỷ lệ có nguồn gốc trong năm mục là 407/500 hay 81,4%.

Chạy trên Windows x64, PostgreSQL 18.4, pgvector 0.8.2 và một luồng tính toán NumPy. Mỗi phương án làm nóng bằng 24 câu rồi chạy ba lượt, mỗi lượt 500 câu. Thời gian tính trên 1.500 mẫu mỗi phương án. Chỉ dùng lượt đầu để đếm câu đúng. Kế hoạch thực thi xác nhận PostgreSQL quét bảng khi đo chính xác và dùng chỉ mục HNSW ở cả bốn mức dò. Cấu hình lưu trữ và máy khác có thể cho tốc độ khác.

- Mảng 10.000 véc-tơ chiếm 39,06 MiB. Bảng PostgreSQL gồm TOAST chiếm 53,31 MiB. Chỉ mục HNSW chiếm thêm 78,13 MiB và mất 4,05 giây để tạo.
- Sau khi đo, hệ điều hành ghi nhận khoảng 74,8 MiB cho tiến trình PostgreSQL quét đủ và 118,9–119,2 MiB cho từng tiến trình HNSW. Tiến trình tạo chỉ mục đạt đỉnh 200,6 MiB. Tiến trình Python dùng chung cho các phép đo chiếm khoảng 94,8 MiB sau khi đo. Các tiến trình có thể dùng chung trang nhớ. Không cộng các số này để tính RAM riêng của một phương án.
- Đồng hồ bắt đầu khi đã có véc-tơ. Tạo trước véc-tơ 10.000 văn bản bằng CPU mất 552,11 giây. Mã hóa 500 câu hỏi và xuất tệp mất thêm 14,63 giây. Thời gian bấm **Tìm nguồn khác** còn gồm nhiều bước khác.

## Dữ liệu và giới hạn

Dùng bản tiếng Việt của [WebFAQ v1, PaDaS Lab](https://huggingface.co/datasets/PaDaS-Lab/webfaq/tree/692dd5d911a9f0172215e82e5fa1fb1fc2cc9c6e), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Xem [bài báo](https://arxiv.org/abs/2502.20936) và [bộ lọc dùng chung](../vietnamese-journeys/public-1000/webfaq_source.py). Chương trình [chọn văn bản](encode_webfaq.py) xác minh SHA-256 của tệp, bỏ ID đã chọn ở bộ 1.000 câu, lọc độ dài và chủ đề, bỏ trùng theo câu hỏi và câu trả lời đã chuẩn hóa. Sau khi sắp xếp bằng hàm băm, lấy tối đa 12 cặp mỗi tên miền. Kết quả có 2.646 tên miền.

Mỗi ghi chú chỉ chứa câu trả lời dài 85–150 ký tự. Cứ 20 dòng lấy câu hỏi gốc của dòng đầu làm truy vấn. Trường câu hỏi không được đưa vào văn bản cần tìm. Có thể vẫn có các câu gần trùng hoặc nguồn khác cũng trả lời đúng. Phép đo chỉ xét một véc-tơ cho mỗi văn bản ngắn, không có câu bị rút nguồn. Không dùng bộ này để ước tính độ chính xác trên thư viện cá nhân, tệp dài nhiều trang hoặc so trực tiếp với mốc 920/940 của bộ khác.

| Thành phần | Dấu kiểm tra |
| --- | --- |
| WebFAQ tiếng Việt, SHA-256 | `040a4e4499999d42ac0c80b1dc48211fb07fb3c06fdb0257f34dffb5be38c422` |
| 10.000 hàng đã chọn theo thứ tự | `75ddc41e9d02bf284b24ec8cf2ea6146ec8f71f56378353ff493a58d4671e6d2` |
| BGE-M3, phiên bản đã ghim | `5617a9f61b028005a4858fdac845db406aefb181` |
| NPZ đã dùng, SHA-256 | `057799dd7ea79a9cb0f6b3202d9103c3e244f7a5be622d255b2125449a347b43` |

## Chạy trên Windows

Dùng môi trường Python của ứng dụng với mô hình [BGE-M3 đã cài](../../docs/operations/LOCAL_SETUP.md#nút-tìm-nguồn-khác) và PostgreSQL có pgvector cho máy đo. Ứng dụng thông thường vẫn chỉ cần PostgreSQL. Đặt bản [vie.jsonl đã ghim](https://huggingface.co/datasets/PaDaS-Lab/webfaq/resolve/692dd5d911a9f0172215e82e5fa1fb1fc2cc9c6e/data/vie.jsonl) ở thư mục tạm với tên `webfaq-v1-vie.jsonl`. Chạy từ gốc repo và chọn đường dẫn NPZ mới ngoài repo. Phần tạo dữ liệu chỉ cần chạy một lần. Có thể dùng lại cùng tệp NPZ khi đo lại.

~~~powershell
$ktPython = "$env:LOCALAPPDATA\KhoTriThuc\venv\Scripts\python.exe"
$ktPgBin = 'C:\Program Files\PostgreSQL\18\bin'
$ktInput = Join-Path $env:TEMP 'deep-scale-input.npz'
$ktReport = Join-Path $env:TEMP 'deep-scale-report.json'
$ktSource = Join-Path $env:TEMP 'webfaq-v1-vie.jsonl'
$ktEncoder = "$env:LOCALAPPDATA\KhoTriThuc\models\bge-m3"
& $ktPython -B -X utf8 evals/deep-scale/encode_webfaq.py --source $ktSource --model-dir $ktEncoder --out $ktInput
if ($LASTEXITCODE -ne 0) { throw 'Không tạo được bộ véc-tơ' }
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
& $ktPython evals/deep-scale/benchmark.py --input $ktInput --pg-bin $ktPgBin --out $ktReport
~~~

Chuẩn bị tệp NPZ với đúng ba mảng. Công cụ đọc dữ liệu số bằng NumPy với allow_pickle=False.

| Mảng | Kiểu và kích thước | Nội dung |
| --- | --- | --- |
| documents | float32, (10000, 1024) | Một véc-tơ đã chuẩn hóa L2 cho mỗi ghi chú, theo thứ tự hàng. Fixture có thể dùng từ năm ghi chú trở lên. |
| queries | float32, (N, 1024) | Véc-tơ câu hỏi đã chuẩn hóa L2, cùng kiểu biểu diễn với ghi chú. |
| targets | int64, (N,) | Số thứ tự hàng bắt đầu từ 0 của đúng một ghi chú nguồn cho từng câu hỏi. |

Công cụ tự tạo PostgreSQL tạm ở ngoài repo, dùng cổng loopback riêng và thông tin đăng nhập sinh mỗi lần chạy, xác minh thư mục dữ liệu trước khi ghi, rồi tắt và dọn cluster. Công cụ dùng bản pgvector đã có sẵn và tạo extension trong cluster tạm. Báo cáo chứa số đo tổng hợp và SHA-256 của NPZ. Câu hỏi, tọa độ véc-tơ, ID nguồn, đường dẫn máy và thông tin kết nối được giữ ngoài JSON.

## Đọc kết quả

- input cho biết số ghi chú, số câu hỏi và mã băm tệp đo. Mỗi phương án làm nóng tối đa 24 câu hỏi giống nhau, sau đó chạy toàn bộ câu hỏi qua ba lượt. Dùng --repeats hoặc --warmup-queries để đổi số lượt hoặc số câu làm nóng. Thứ tự câu hỏi được xáo với seed cố định. Thứ tự sáu phương án được luân phiên trong từng lượt. Mỗi thời điểm chỉ có một câu hỏi đang chạy. Điểm chất lượng lấy từ lượt đo đầu tiên.
- arms.*.gold.top1 và top5 đếm số câu tìm thấy đúng ghi chú nguồn tại vị trí đầu hoặc trong năm kết quả đầu.
- arms.*.vs_exact.postgres_exact.neighbor_recall_at_5 đo số hàng xóm trùng với năm hàng xóm của quét PostgreSQL chính xác, chia cho 5 × số câu hỏi. vs_exact.numpy_exact dùng mốc NumPy. So sánh top1 còn có tỷ lệ trùng hàng xóm đứng đầu. gains và losses đếm số câu tìm thêm hoặc mất đúng nguồn so với cùng mốc. Điểm cosine bằng hoặc rất sát nhau có thể đổi vị trí giữa hai nhánh chính xác do cách làm tròn và xử lý đồng hạng.
- latency đo từ lúc chạy tìm kiếm trên véc-tơ có sẵn đến khi nhận được tối đa năm ID. PostgreSQL gồm chuyển tham số nhị phân, vòng loopback, thời gian truy vấn và đọc kết quả. NumPy gồm chấm điểm toàn ma trận và chọn năm hàng đầu trong tiến trình Python. P50 là trung vị, P95 là hạng làm tròn lên. latency_speedup_vs_exact là thời gian của mốc chính xác chia cho thời gian của phương án đang xem.
- arms.*.postgres.checked_plans ghi các nút đã chạy thật từ EXPLAIN ANALYZE trên tối đa ba câu mẫu. Nhánh chính xác dùng quét tuần tự toàn bảng. Bốn nhánh HNSW yêu cầu PostgreSQL dùng chỉ mục để đo riêng chi phí truy vấn HNSW. unforced_plan lưu kế hoạch trên một câu mẫu cho từng ef_search với thiết lập planner bình thường. Kiểm tra mục này trước khi suy ra hệ thống sẽ tự chọn chỉ mục.
- index_build.wall_ms đo CREATE INDEX đến khi trả về thành công, với thiết lập ghi bền mặc định của cluster. storage ghi kích thước mảng số, bảng gồm TOAST, chỉ mục HNSW và tổng dung lượng quan hệ. Chi phí tạo véc-tơ, nhập bảng và khởi động PostgreSQL nằm ngoài đồng hồ tạo chỉ mục.
- memory và backend_memory ghi working set/RSS và mức RSS cao nhất trong vòng đời tiến trình do hệ điều hành báo. Có ảnh chụp cho Python, postmaster, backend dùng để tạo chỉ mục và từng backend thực thi truy vấn. Mốc backend truy vấn trước làm nóng được lấy sau các câu kiểm tra kế hoạch. Các số này có thể tính lặp trang dùng chung và không đo riêng bộ nhớ của một truy vấn. Giá trị null nghĩa là hệ điều hành không cung cấp số đo.

Xem nhanh sáu phương án trong PowerShell.

~~~powershell
$ktResult = Get-Content -LiteralPath $ktReport -Raw | ConvertFrom-Json
$ktResult.arms.PSObject.Properties | ForEach-Object {
    $ktArm = $_.Value
    [PSCustomObject]@{
        PhuongAn = $_.Name
        Top1 = $ktArm.gold.top1.hits
        Top5 = $ktArm.gold.top5.hits
        Gains5 = $ktArm.vs_exact.postgres_exact.top5.gains
        Losses5 = $ktArm.vs_exact.postgres_exact.top5.losses
        Recall5 = $ktArm.vs_exact.postgres_exact.neighbor_recall_at_5
        P50ms = $ktArm.latency.p50_ms
        P95ms = $ktArm.latency.p95_ms
    }
} | Format-Table
~~~

Số đo áp dụng cho truy vấn đã làm nóng, một máy, một chỉ mục, một nhãn nguồn mỗi câu và dữ liệu đứng yên. Kết quả chưa bao gồm tạo embedding, lọc quyền hoặc thư mục, hợp nhất từ khóa, xếp hạng lại, cập nhật chỉ mục, truy vấn đồng thời, hay toàn bộ nút Tìm nguồn khác.

## Kiểm thử

Script kiểm thử tạo fixture tổng hợp ngay trên máy. Khi có biến sau, nó chạy đủ các phương án trên PostgreSQL thật và kiểm tra loại quét thực thi. Thiếu biến thì chỉ chạy các kiểm thử NumPy, dữ liệu đầu vào và cách chấm điểm.

~~~powershell
$env:KT_SCALE_TEST_PG_BIN = $ktPgBin
& $ktPython -m unittest discover -s evals/deep-scale -v
~~~
