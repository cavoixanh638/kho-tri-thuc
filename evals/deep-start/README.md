# G05 · Đo lượt Tìm nguồn khác đầu tiên

Chỉ chạy trên môi trường thử của AI/điều phối, không trên máy Windows đang dùng kho thật. Cần Python 3.13 và dependencies backend, PostgreSQL 18 binaries (initdb, pg_ctl), tài khoản hệ điều hành không phải root trên Linux. Không có tài khoản Drive, không đọc .env của ứng dụng, không tải mô hình. Runner khởi tạo cụm PostgreSQL dùng một lần, loopback cổng ngẫu nhiên, xóa cùng thư mục tạm sau khi kết thúc. Dùng một môi trường chặn Internet ở cấp hệ điều hành (chỉ cho phép loopback); Python audit guard và các biến offline chỉ là lớp bổ sung, không phải sandbox native. Không chạy trên hạ tầng chứa dữ liệu thật.

Từ repo checkout sạch của PR #110, dùng các thư mục mô hình **đã chuẩn bị** (BGE-M3 và BGE reranker) trong môi trường thử, không lấy tài khoản/dữ liệu riêng của chủ kho.

```bash
python -m unittest discover -s evals/deep-start -v
python evals/deep-start/benchmark.py --pg-bin /path/to/postgresql/bin --model-dir /isolated/models/bge-m3 --reranker-dir /isolated/models/bge-reranker-v2-m3 --processes 3 --repeats 5 --notes 12 --out tmp/g05-cold.json
python evals/deep-start/benchmark.py --pg-bin /path/to/postgresql/bin --fallback-only --out tmp/g05-fallback.json
```

Nếu không đủ mô hình đúng pin, runner ghi NOT_RUN và thoát mã 2; fallback-only là phép đo riêng, không phải số đo BGE. Báo cáo mô hình thiếu không được gọi là PASS G3. Mô hình được kiểm SHA-256 trước phép đo và encoder vẫn kiểm lại đầy đủ trong mỗi tiến trình. Không loại bỏ kiểm tra hash để lấy tốc độ.

**Phương án thử nghiệm**: ORT mặc định đối chiếu ORT_ENABLE_BASIC chỉ trong tiến trình con; không đặt cấu hình này vào app hoặc khởi động Windows. Mỗi arm có cache riêng. Tạo chỉ mục trước bằng SearchService trong tiến trình khác, sao chép cache trước mỗi lượt persisted; empty dùng thư mục trống. Đảo thứ tự arm theo lượt. Đo startup từ đầu module đến sau Django/setup/kiểm tra endpoint, trước truy vấn và trước nạp model; process_wall_ms là tổng từ parent spawn đến exit, không phải startup. OS filesystem cache không được xóa; không suy thành đo ổ đĩa cold. Đo cold đầu, 5 lượt cùng câu, câu khác, đổi owner, sửa và xóa note trong transaction rollback. Báo cáo tóm tắt có breakdown cold từng giai đoạn và basic_minus_default (giá trị âm là giảm thời gian/bộ nhớ). Profile lưu thời gian inclusive/exclusive nano giây và số cache hit/miss; thời gian tổng SearchService bao gồm cả đường prior/fallback không có hook. Reranker được đo bằng wrapper trong runner. Bộ nhớ RSS/high-water (bytes), p95 nearest-rank; tách số đo prebuild khỏi cold. Không ghi nội dung câu hỏi/ghi chú hoặc bí mật vào report. Các ID tổng hợp/công khai được phép lưu.

## Đối chiếu 1.000 câu (bắt buộc trước đề xuất đổi cấu hình)
Dùng bộ công khai đã dựng từ hướng dẫn [TIM_SAU_NGOAI_TUYEN](../vietnamese-journeys/public-fusion/TIM_SAU_NGOAI_TUYEN.md), không sửa corpus và dữ liệu gốc. Chỉ đọc bộ đã có, không chạy các bước tải mạng. Lệnh cùng môi trường và model pin:
```bash
python evals/deep-start/benchmark.py --pg-bin /path/to/postgresql/bin --model-dir /isolated/models/bge-m3 --reranker-dir /isolated/models/bge-reranker-v2-m3 --corpus tmp/public-1000/corpus.json --raw-dir tmp/public-1000/input --out tmp/g05-quality.json
```
Hai arm dùng cùng PostgreSQL fixture, 940 note, 658 URL, 1.000 query; cache riêng. Tiến trình tìm chỉ nhận nội dung nguồn, câu hỏi và bộ lọc; đáp án được giữ riêng ở tiến trình chấm. So sánh toàn bộ SearchPage qua hash ổn định (thứ tự, điểm, evidence, cursor, flags), top5 mặc định với lịch sử, đúng nguồn với mốc 920/940, 19/19 câu “Không”, 60 câu rút nguồn; liệt kê tăng/mất so với arm mặc định và mốc lịch sử. Không coi số lượng gợi ý khi rút nguồn là đáp án đúng. Đòi không mất nguồn đúng so với arm live, giữ các câu mặc định, không fallback, không sửa gate. Đây là phép đo SearchService, không phải nghiệm thu HTTP/browser mở 5.000 kết quả; chạy lại offline_button.py nguyên bản trên phiên bản được duyệt để xác nhận lớp HTTP. Nếu benchmark không đủ điều kiện hoặc candidate chậm hơn, giữ nguyên ORT mặc định. Không đẩy thời gian chờ sang startup.

## Quay lui
Không migration/config API, không sửa thuật toán mặc định. Bỏ chạy runner để tắt thử nghiệm; cache thử nằm trong thư mục tạm. Có thể revert các commit G05 mà không chạm dữ liệu hoặc commit nhóm khác. Không tự merge/deploy.
