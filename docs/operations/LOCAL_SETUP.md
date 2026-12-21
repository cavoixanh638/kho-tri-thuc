# Chạy scaffold Kho Tri Thức

Các lệnh Docker Compose bên dưới đã chạy trên runner Ubuntu 24.04 của GitHub Actions. [Kết quả kiểm thử](https://github.com/cavoixanh638/kho-tri-thuc/actions/runs/44320811635)

## Khởi động

Dùng một bản checkout từ GitHub trong môi trường có Docker và Docker Compose v2. Từ thư mục gốc repo, tạo `.env` từ mẫu nếu chưa có file này. Mẫu chứa giá trị dành riêng cho môi trường phát triển.

```bash
cp .env.example .env
docker compose config --quiet
docker compose up --detach --build --wait --wait-timeout 120
```

Compose khởi động PostgreSQL và chạy migration trước khi mở API. Worker khởi động sau khi API qua health check. PostgreSQL dùng volume riêng và chỉ được truy cập trong mạng Compose.

- Mở [Kho Tri Thức](http://127.0.0.1:5173) để thấy trạng thái kết nối của UI.
- [API health](http://127.0.0.1:8000/api/v1/health) trả `{"status":"ready"}` khi kết nối được PostgreSQL. Cùng endpoint qua [proxy frontend](http://127.0.0.1:5173/api/v1/health) dùng để kiểm tra đường đi từ web.
- Có thể đổi `API_PORT` và `WEB_PORT` trong `.env` khi cổng host đang bận.

## Trọng số BGE cho tìm kiếm gần nghĩa

BGE chạy trên CPU và giữ trọng số tại máy chạy ứng dụng. Lần chuẩn bị đầu cần
khoảng 588 MB tải xuống. Lệnh chuẩn bị kiểm SHA-256 và dùng lại các tệp đã hợp lệ.
Ứng dụng dùng xếp hạng dự phòng khi chưa có model.

Trên Windows, `python tools/windows/launch.py setup` tự chuẩn bị model tại
`%LOCALAPPDATA%/KhoTriThuc/models/bge-reranker-v2-m3`. Nếu bước tải thất bại,
setup tiếp tục. Có thể chạy lại riêng bước này từ `apps/backend`.

```powershell
& "$env:LOCALAPPDATA/KhoTriThuc/venv/Scripts/python.exe" -m search.prepare_bge
```

Với Docker Compose, chạy lệnh sau một lần trước khi khởi động stack để đưa trọng số vào
volume `search-models`. Thư mục mặc định trong container là
`/var/lib/kho-tri-thuc/models/bge-reranker-v2-m3`.

```bash
docker compose run --rm --no-deps --build api python -m search.prepare_bge
```

Có thể thêm `--from-dir <đường-dẫn-model>` để xác minh và sao chép bộ trọng số
đã có mà không cần mạng. Nếu chạy trong Docker, đường dẫn nguồn phải được gắn vào
container. Biến `SEARCH_BGE_MODEL_DIR` chỉ tới thư mục chứa `config.json`,
`tokenizer.json` và thư mục con `onnx`. Trong Compose, chọn đường dẫn trong
volume model để giữ tệp giữa các lần tạo container. Đặt biến thành chuỗi rỗng
để tắt BGE. Tiến trình tìm kiếm chỉ đọc tệp local.

### Nút Tìm nguồn khác

Sau khi tìm như thường lệ, bấm **Tìm nguồn khác** để xem tối đa năm ghi chú cho chính câu hỏi vừa nhập. Bấm một ghi chú để đọc nội dung. Nếu còn nhớ tên, địa điểm hoặc trang web, chọn **Thêm chi tiết** để thu hẹp kết quả. **Về kết quả ban đầu** mở lại cách tìm mặc định.

Bước tìm sâu chạy trên CPU của máy. Nó dùng BGE-M3 để so sánh câu hỏi với ghi chú và từng đoạn, kết hợp với tìm từ khóa và dùng bộ BGE ở trên để xếp thứ tự. Ứng dụng chỉ xét những mục người dùng có quyền mở theo bộ lọc hiện tại. Nó đọc địa chỉ nguồn đã lưu trong thư viện. Mỗi lượt tìm tốn 0 đồng phí API.

Trên Windows, lệnh `python tools/windows/launch.py setup` chuẩn bị cả hai mô hình. Từ thư mục gốc repo, có thể cài riêng BGE-M3 bằng lệnh dưới đây. Lần đầu cần tải khoảng 2,3 GB và cần khoảng 4,6 GB dung lượng trống trong lúc chuyển đổi. Những lần sau lệnh kiểm tra và dùng lại các tệp đã có.

```powershell
& "$env:LOCALAPPDATA/KhoTriThuc/venv/Scripts/python.exe" tools/search/prepare_deep.py
```

Để cài trên máy ngoại tuyến, chép thư mục BGE-M3 đã chuẩn bị từ máy khác rồi thêm `--from-dir <thư-mục>` vào lệnh. Thư mục gồm `model.onnx`, `model.onnx_data`, `tokenizer.json` và `colbert_linear.pt`. Lệnh kiểm SHA-256 của cả bốn tệp. Bộ xếp hạng thứ hai dùng cách cài ngoại tuyến ở mục trên.

Với Docker, lệnh sau đọc công cụ từ bản checkout và ghi mô hình vào volume `search-models`. Sau khi nhập nhiều ghi chú, lệnh thứ hai tính trước chỉ mục để lượt bấm đầu tiên nhanh hơn.

```bash
docker compose run --rm --no-deps -v "$PWD:/source:ro" api python /source/tools/search/prepare_deep.py
docker compose exec -T api python manage.py prepare_deep_index
```

### Tính trước sau khi lưu

Khi đã chuẩn bị đủ hai mô hình, thao tác thêm hoặc sửa ghi chú và việc trích văn bản từ tệp sẽ xếp lịch tính véc-tơ sau khi lưu thành công. Tiến trình `search-worker` chạy riêng với lệnh `python manage.py run_worker --queue deep-search`. Tiến trình thường vẫn chạy `python manage.py run_worker` để xử lý các việc khác. Compose khởi động cả hai khi chạy toàn bộ dịch vụ. Nếu chọn từng dịch vụ, nhớ thêm `search-worker`.

- Trên Windows, chỉ mục nằm ở `%LOCALAPPDATA%/KhoTriThuc/deep-search-cache`. Docker dùng volume `deep-search-cache`. API và tiến trình tìm sâu cần dùng cùng thư mục đệm và cùng phiên bản mô hình. Giữ thư mục này riêng trên máy.
- Để giảm tải sau khi lưu, đặt `SEARCH_DEEP_INDEX_ENABLED=0` trong môi trường của ứng dụng và các tiến trình nền rồi khởi động lại. Tiến trình tìm sâu sẽ chờ, không lấy việc. Đặt lại `1` và khởi động lại để tiếp tục. Cờ này chỉ điều khiển tính trước. Nút **Tìm nguồn khác** vẫn tính phần còn thiếu khi được bấm. Khi thiếu mô hình, nút dùng cách tìm dự phòng có sẵn.
- Chạy `prepare_deep_index` sau khi cài mô hình cho kho cũ hoặc sau khi khôi phục mà thiếu tệp đệm. Lệnh chỉ dùng văn bản đã trích. Với DOCX trích từ phiên bản v5, vị trí khối còn dùng được. Muốn thêm tên đề mục của Word, cần trích lại từ bản gốc bằng phiên bản v6.
- Kiểm tra bằng `docker compose logs --tail=30 search-worker`. Lệnh `--check` bên dưới chỉ thử kết nối PostgreSQL. Để xác nhận tính trước, [thử một tệp có vị trí biết trước](../../evals/deep-start/TIM_THEO_TUNG_PHAN.md#cách-kiểm-tra-lại) và kiểm tra việc `prepare_deep_index` chuyển sang `done`. Nếu việc thất bại, kiểm tra bốn tệp BGE-M3 và quyền ghi thư mục đệm. Việc tính trước có thể thử lại tối đa 5 lượt.

## Kiểm tra

```bash
docker compose exec -T api python manage.py check --database default
docker compose exec -T api python manage.py makemigrations --check --dry-run
docker compose exec -T api python manage.py migrate --check
docker compose exec -T api python manage.py test
docker compose exec -T worker python manage.py run_worker --check
docker compose exec -T search-worker python manage.py run_worker --queue deep-search --check
```

Image frontend chạy `npm ci` và `npm run build`. Job CI còn rollback và áp lại migration `sessions` trên database dùng một lần. [Workflow kiểm thử](../../.github/workflows/smoke.yml)

## Dọn môi trường dùng một lần

Lệnh dưới dừng các container và **xóa volume PostgreSQL của stack này**. Chỉ chạy khi dữ liệu thử có thể bỏ.

```bash
docker compose down --volumes
```
