# G09 · Kiểm tra tiếp nhận nhiều nguồn và trích nội dung

[Kế hoạch và 10 đề bài](../README.md) · [Kiểm tra trên Windows](../Kiem-tra-Windows.md) · [193 chức năng](../193-chuc-nang.csv) · [90 mục kiểm tra](../90-muc-nghiem-thu.csv) · [PR đang làm cho G09](https://github.com/cavoixanh638/kho-tri-thuc/pulls?q=is%3Apr+is%3Aopen+head%3Atask%2Fg09-source-intake)

**Nếu bạn được giao G09, hãy làm riêng việc này.** Bắt đầu từ bản mới nhất của [main](https://github.com/cavoixanh638/kho-tri-thuc/tree/main). Kiểm tra nhánh và PR của G09 trước để tránh làm trùng. Ghi G09 ở đầu tiêu đề PR để người điều phối tìm được.

Bạn phụ trách riêng luồng G09. Nhánh đề xuất là `task/g09-source-intake`. Mức ưu tiên P1. Mã G trong tên luồng là ký hiệu phân công, khác với mã báo cáo nghiên cứu trong danh mục.

Làm trực tiếp trên GitHub tại https://github.com/cavoixanh638/kho-tri-thuc bằng môi trường riêng của bạn. Không dùng máy Windows, dữ liệu cá nhân, tài khoản Drive hay thông tin đăng nhập của chủ kho. Không gọi dịch vụ trả phí, không bật Billing, không thay đổi cách tìm mặc định hoặc chức năng Tìm nguồn khác ngoài phạm vi được giao.

Mốc đối chiếu là main tại 486114b472fa03bcc13a69a8cacce259a1340caa, ngày 13/12/2026. Trước khi làm, kiểm tra main và các PR đang mở. Nếu main đã tiến lên, dùng bản mới, kiểm tra chênh lệch và tránh viết lại phần đã có. Đọc AGENTS.md, docs/CURRENT_STATE.md, docs/MASTER_PLAN.md, docs/CAPTURE_AND_ORGANIZE.md, docs/ROADMAP_AND_TESTS.md và docs/REPOSITORY_LAYOUT.md theo phần liên quan. Phân biệt chỉ dẫn hiện hành với ghi chép lịch sử. Danh mục có 193 mã nằm ở https://github.com/cavoixanh638/kho-tri-thuc/blob/b6ad876af5661c7163a2cb3d5944a69c406dcb28/docs/FEATURE_CATALOG_AND_PLAN.md trong PR #102. Không lấy bản nháp làm nhánh nền.

## Mục tiêu và đầu ra

Lập ma trận nguồn đã chạy và còn thiếu. Ưu tiên Markdown có dấu, HTML, DOCX, XLSX, PDF có cột, PDF quét hoặc khóa, phụ đề và video có hoặc thiếu lời. Với web, Facebook, YouTube và TikTok dùng mẫu hợp pháp hoặc phản hồi mô phỏng được ghi nhãn rõ. Trích nội dung và vị trí trang, đoạn hay mốc khi có cơ sở. Khi chỉ có tiêu đề, không mô tả như đã đọc hoặc nghe được. Không dùng thông tin đăng nhập hay dịch vụ trả phí.

## Phạm vi được sửa

apps/backend/processing/source_*.py, document_extract.py, document_job.py, video*.py, transcript_job.py, transcribe.py, kiểm thử mới của các luồng này và evals/source-intake/. Không sửa storage, search, catalog, clipper hay giao diện chung.

## Điều kiện kiểm tra

Kiểm tra mã hóa, giữ nguyên ghi chú, trích lại có phiên bản, vị trí cũ khi nguồn đổi, lỗi mạng, nội dung trống, không có quyền và xử lý lại. Bảo đảm không nhân bản, không treo hàng đợi. Kế thừa phép đo 20 PDF trong evals/pdf, không tự đổi thư viện theo một ví dụ. Ghi phần cần thử thật và điều kiện quyền. Không biến chạy mô phỏng thành kết quả trên nhà cung cấp thật.

Đối chiếu KT-101/102/108/112/113 · CAP-04, CLIP-02/11, SOURCE-04/11, GATE-05 · U05, U18, U21.

## Cách bàn giao trên GitHub

1. Dùng nhánh riêng từ main. Nếu đã có nhánh đang làm, chỉ tiếp tục trên đó khi bạn được giao phụ trách. Khi có người khác đang thực hiện, báo đường dẫn để tránh làm trùng. Không đè thay đổi của nhóm khác. Khi phát hiện chồng tệp, giữ phần độc lập và ghi yêu cầu phối hợp trong PR. Không tự gộp, đóng PR hay triển khai.
2. Khảo sát, tái hiện, làm phần còn thiếu trong phạm vi, chạy kiểm thử, xử lý các lỗi do mình gây ra. Kiểm thử bằng PostgreSQL và dữ liệu cách ly. Không sửa yêu cầu nghiệm thu để biến lỗi thành đạt. Không tạo thay đổi chức năng khi chỉ cần chứng cứ. Nếu mục đã đủ, báo liên kết và lý do, không tạo PR rỗng.
3. Đưa thay đổi và bằng chứng lên chính nhánh đó. Mở PR nháp về main khi có thay đổi có ý nghĩa. Cập nhật sau từng mốc vào mô tả PR hoặc tệp riêng của luồng, gồm mã công việc, phần đã làm, SHA mã và SHA đã thử, lệnh chạy, số đạt/lỗi/chưa chạy và lý do, liên kết CI, giới hạn, cách quay lui và bước tiếp. Không đưa khóa, tài khoản, tên tệp cá nhân hoặc ảnh từ kho thật lên GitHub.
4. Đọc kết quả từng bước CI trên đúng commit. Nếu thiếu môi trường, ghi rõ phần nào chưa chạy và hoàn thành các phần độc lập còn làm được. Chỉ G00 sửa tài liệu tổng, danh mục chung và workflow chung. Kết thúc bằng link PR, phần còn chờ và hướng dẫn kiểm tra sau khi tích hợp.

Ghi mốc bàn giao riêng ở `docs/workstreams/parallel-20261215/ket-qua/G09.md` nếu cần lưu bằng chứng lâu dài. Không sửa tệp của luồng khác.

## Mã tham khảo để đối chiếu

Chỉ xử lý những phần liên quan đến mục tiêu và phạm vi đã giao. Các mã dưới đây giúp tra cứu và ghi nhận việc còn lại.

- Mã chức năng trong danh mục #102 gồm CAP-04, CLIP-02, CLIP-11, SOURCE-04, SOURCE-11, GATE-05.

- Mã đối chiếu trong kế hoạch gồm KT-101, KT-102, KT-108, KT-112, KT-113, U05, U18, N07, N16.

Các PR có thể dùng để đối chiếu gồm #71, #68, #15.
