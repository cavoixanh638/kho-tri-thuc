# G09 — Ma trận tiếp nhận và trích nội dung

Phạm vi KT-101/102/108/112/113, U05/U18/U21, N07/N16; CAP-04, CLIP-02/11,
SOURCE-04/11, GATE-05. Tiếp tục [PR #108](https://github.com/cavoixanh638/kho-tri-thuc/pull/108),
theo [bàn giao #114](https://github.com/cavoixanh638/kho-tri-thuc/pull/114). Main đối chứng
`49a516829be823e91eeb5835aba3349405f4a1de`. Chỉ dùng dữ liệu tự sinh/phản hồi mô phỏng; không dùng kho người dùng,
tài khoản Drive, cookies, API trả phí hoặc bật OCR/ASR bên ngoài.

## Ma trận kiểm chứng

Kết quả cũ: [CI #49441379911](https://github.com/cavoixanh638/kho-tri-thuc/actions/runs/49441379911),
code SHA `224e53d60dab6d5e8d49b312f499509d3bed6044`. Django 540 bài: 529 đạt, 1 lỗi, 1 thất bại, 9 bỏ qua.
Hai ca lỗi liên quan G09: khóa organize vượt 128 ký tự, và retry mất phản hồi
Drive chưa dọn staging (do lỗi enqueue trong transaction). Không lấy kết quả
cũ làm PASS cho bản mới. Trạng thái bản mới theo run trên đúng SHA tại PR #108.

| Nguồn / tình huống | Bằng chứng kiểm tra (fixture, không phải provider thật) | Phần còn chờ |
| --- | --- | --- |
| Markdown/TXT có dấu/BOM | test_g09_formats, test_document_extract: UTF-8/16/32, byte gốc, cắt ở biên Unicode, mã hóa hỏng | Tệp thật đa mã hóa không BOM |
| HTML tải lên | test_g09_formats: bỏ nav/script, title-only không phải text; giữ byte gốc | HTML động/JS, charset ngoài UTF có BOM |
| DOCX | test_document_extract: đoạn + bảng Unicode, block | Tài liệu phức tạp, header/footer, bản thật |
| XLSX | test_document_extract: sheet/row, ô B2, giữ dấu | Công thức chưa có cached value, bảng lớn thật |
| PDF hai cột | test_g09_formats: 2 token đúng trang; không chứng minh thứ tự toàn văn | Đọc đúng thứ tự trên nhiều layout |
| PDF ảnh, hỗn hợp, khóa/hỏng | test_g09_formats + test_document_extract: ảnh không có chữ, hỗn hợp partial, khóa không bypass, parser fallback | OCR chất lượng chưa thử, không tự bật |
| SRT/WebVTT tải lên | test_g09_formats: cue + start/end, lỗi thời gian, cue cuối bị cắt, empty/malformed; test_g09_versions: giữ mốc cũ trong lịch sử; test_g09_review: tách đoạn qua 0–3 dòng trống, CRLF, mã đoạn và mốc lỗi | Không suy mốc video đã được xác minh; phụ đề tự lấy từ nền tảng chưa làm |
| Web | test_source_fetch/test_source_http/test_source_jobs: HTTP 401/403/404/429/503, timeout, redirect/SSRF, metadata/empty, retry | Đo 20 bài public đa layout chưa chạy mới |
| Facebook | test_g09_formats: title-only; test_video_jobs/test_video_download: tải/verify/lỗi/retry bằng fixture | Provider thật chưa chạy; không đăng nhập hoặc vượt quyền |
| YouTube / TikTok | test_g09_formats: title-only, không transcript; HTTP lỗi chung | 10 URL public/blocked mỗi nhóm, media/caption thật NOT_RUN |
| Media có lời / không lời | test_transcript: timed segment mock, rỗng, checksum, lỗi model, mất lease, retry | ASR/codec thực tế mới chưa chạy; thiếu local model/fixture |
| Thay đổi phiên bản nguồn | test_g09_versions + test_source_jobs: giữ ghi chú, lượt gửi và mốc cũ; test_g09_review: ẩn kết quả và gợi ý cũ khi bản mới đã xác minh rỗng/hỏng, giữ bản đọc được khi lỗi cùng hash | Trích lại nguồn thật sau tích hợp |
| Upload mất phản hồi | test_g09_upload_recovery + storage.test_uploads: FakeDrive đã ghi nhưng mất phản hồi, stage còn, retry xác minh rồi mới xóa, một Asset/Event/Job organize | Drive thật NOT_RUN |
| Mất quyền lúc xử lý | storage.test_drive_recovery_permissions (G07): stage được giữ khi mapping bị supersede | Drive thật NOT_RUN |

Kế thừa [20 PDF tiếng Việt](../pdf/README.md) (60 lượt, 3 parser, 40/42 anchor
đúng trang mỗi parser; pypdf 16/20 probe thứ tự, PDFium 16/20, PyMuPDF 19/20).
Không đổi parser mặc định, không chạy lại corpus có mạng, không suy độ chính xác
toàn văn hoặc OCR. PDFium fallback vẫn giữ.

## Hồi quy từ đợt rà soát 17/12/2026

Bộ `test_g09_review` giữ 11 tình huống của đợt rà soát. Hai nhóm lỗi được
kiểm tra qua trích phụ đề và tìm kiếm PostgreSQL. Ca bổ sung kiểm tra WebVTT
có mã đoạn, dòng trắng chứa dấu cách hoặc tab, CRLF, mốc hỏng giữa hai đoạn,
tệp sai mã hóa, lỗi đọc tạm thời, thử lại và phiên bản nguồn đổi trong lúc đọc.

Khi hash đã xác minh thay đổi, các đoạn của hash cũ chuyển sang `stale`
cùng các gợi ý liên quan đang hoạt động. Lịch sử giữ nguyên đoạn, hash và
mốc cũ. Nếu không đọc được bản mới, `Asset` vẫn ghi hash và phiên bản
hiện tại, còn `Item.content_extract` ghi trạng thái trích. Thử lại với
cùng bản đã xác minh có thể ghi kết quả khi đọc được. Khi lỗi tạm thời
xảy ra với cùng hash, kết quả tốt vẫn được dùng. Tiến trình bỏ kết quả
nếu hash hoặc số phiên bản đã đổi trong lúc đọc.

Dòng trống dư không làm nhảy số đoạn. Nếu mất dấu phân cách, trình trích
tách tại các dòng thời gian nhận diện được và báo `partial`. Với WebVTT
thiếu dấu phân cách, dòng ngay trước một mốc mới có thể là mã đoạn hoặc
dòng lời cuối của đoạn trước. Trình trích ưu tiên không đưa mã đoạn vào
lời và đánh dấu đọc một phần. Phiên bản bộ trích mới có hiệu lực ở lần
trích tiếp theo.

## Cách chạy trên PostgreSQL cách ly

Tại checkout nhánh G09, dùng Docker Compose với project và database thử riêng,
không dùng .env hoặc volume production. Các lệnh sau dùng service api đã khởi
động với PostgreSQL disposable; CI sẵn có chạy toàn bộ, không sửa workflow.

```sh
docker compose exec -T api python manage.py test processing.test_g09_review processing.test_g09_formats processing.test_g09_versions processing.test_g09_upload_recovery processing.test_document_extract storage.test_uploads storage.test_drive_recovery_permissions
docker compose exec -T api python manage.py test processing.test_source_fetch processing.test_source_http processing.test_source_jobs processing.test_transcript processing.test_video_jobs processing.test_video_download
docker compose exec -T api python manage.py test
```

Chỉ gắn PASS khi đọc log trên đúng SHA; thử nghiệm thu sau tích hợp với G01/G07
và G06, sử dụng bản sao thử. Không thay đổi search/storage/catalog/clipper/UI,
không migration. Rollback: bỏ PR hoặc revert các thay đổi G09 (không revert main
đã nhập); không xóa stage/derived/history thủ công. Không merge/deploy.
