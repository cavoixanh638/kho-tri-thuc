# G06 · Kiểm tra trình xem PDF, âm thanh và video

[Kế hoạch và 10 đề bài](../README.md) · [Kiểm tra trên Windows](../Kiem-tra-Windows.md) · [193 chức năng](../193-chuc-nang.csv) · [90 mục kiểm tra](../90-muc-nghiem-thu.csv) · [PR đang làm cho G06](https://github.com/cavoixanh638/kho-tri-thuc/pulls?q=is%3Apr+is%3Aopen+head%3Atask%2Fg06-media-viewer)

**Nếu bạn được giao G06, hãy làm riêng việc này.** Bắt đầu từ bản mới nhất của [main](https://github.com/cavoixanh638/kho-tri-thuc/tree/main). Kiểm tra nhánh và PR của G06 trước để tránh làm trùng. Ghi G06 ở đầu tiêu đề PR để người điều phối tìm được.

Bạn phụ trách riêng luồng G06. Nhánh đề xuất là `task/g06-media-viewer`. Mức ưu tiên P1. Mã G trong tên luồng là ký hiệu phân công, khác với mã báo cáo nghiên cứu trong danh mục.

Làm trực tiếp trên GitHub tại https://github.com/cavoixanh638/kho-tri-thuc bằng môi trường riêng của bạn. Không dùng máy Windows, dữ liệu cá nhân, tài khoản Drive hay thông tin đăng nhập của chủ kho. Không gọi dịch vụ trả phí, không bật Billing, không thay đổi cách tìm mặc định hoặc chức năng Tìm nguồn khác ngoài phạm vi được giao.

Mốc đối chiếu là main tại 486114b472fa03bcc13a69a8cacce259a1340caa, ngày 13/12/2026. Trước khi làm, kiểm tra main và các PR đang mở. Nếu main đã tiến lên, dùng bản mới, kiểm tra chênh lệch và tránh viết lại phần đã có. Đọc AGENTS.md, docs/CURRENT_STATE.md, docs/MASTER_PLAN.md, docs/CAPTURE_AND_ORGANIZE.md, docs/ROADMAP_AND_TESTS.md và docs/REPOSITORY_LAYOUT.md theo phần liên quan. Phân biệt chỉ dẫn hiện hành với ghi chép lịch sử. Danh mục có 193 mã nằm ở https://github.com/cavoixanh638/kho-tri-thuc/blob/b6ad876af5661c7163a2cb3d5944a69c406dcb28/docs/FEATURE_CATALOG_AND_PLAN.md trong PR #102. Không lấy bản nháp làm nhánh nền.

## Mục tiêu và đầu ra

Đọc issue #96, evals/media-viewer và các ca J6B hiện có. Bổ sung các trường hợp còn thiếu trên dữ liệu thử cô lập. Kiểm tra chính xác trang PDF, phiên bản, quyền, tua media, thời gian mở lần đầu, lần sau và thông báo khi mất quyền, tệp đổi, mạng gián đoạn. Chỉ sửa lỗi tái hiện được. Không tự nới giới hạn PDF 24 MiB, không lưu tệp riêng tư lâu hơn chính sách hiện hành.

## Phạm vi được sửa

apps/backend/storage/viewer_api.py, pdf_page_api.py, pdf_source_cache.py, apps/web/src/AssetPreview.tsx và các bài thử mới tách riêng trong evals/viewer-reliability/ hoặc tests của trình xem. Không đổi storage/service.py, Drive thật, màn hình ItemScreen hay kịch bản dùng chung.

## Điều kiện kiểm tra

PDF nhiều trang có nội dung khác nhau, hỏng, khóa, sát giới hạn và quá giới hạn. Video có mốc, tua 2,5 và 9,5 giây, Range 206/416, hết hạn, sai chủ sở hữu, đổi phiên bản, ghi chú không thay đổi. Đo số byte và thời gian. Tách bạch trình duyệt thử, đọc Drive thật và nghiệm thu của người dùng. Không đóng #96 chỉ dựa trên dữ liệu mô phỏng.

Đối chiếu Issue #96 · KT-010, KT-109, KT-116, KT-128 · SOURCE-02/03, GATE-04 · G2, G4.

Dữ liệu tổng hợp đã kiểm trên Windows ngày 13/12/2026, bản 486114b
- Gửi một PDF thử 45.192 byte qua giao diện thật. Biên nhận 92 ms. Từ khi máy chủ tiếp nhận đến khi xác minh Drive mất 3,966 giây. Đã mở được trang PDF, đọc lại từ Drive đúng từng byte và SHA-256. Có đúng một bản theo mã tệp. Thử lại bằng đường đọc từng phần cũng khớp.
- Lỗi đã tái hiện. Thư viện mở được tệp nhưng Lịch sử tiếp nhận lọc đúng ngày và Vừa tiếp nhận không hiển thị. Mục thử có một Asset, không có CaptureEvent. Khôi phục vẫn giữ nguyên tình trạng này. Chưa sửa bằng tay.
- Sao lưu v5 sau tải lên, khôi phục vào PostgreSQL 18 riêng khớp 18/18 nhóm. Đọc được tệp gốc lưu riêng. Kiểm tra đối chiếu chỉ đọc 3 lần PDF và 3 đoạn MP4 đều khớp. Không suy thành nghiệm thu phát/tua toàn bộ video hay kiểm thử tải lớn.
- Khi chặn kết nối ra ngoài cho tiến trình tìm trên bản khôi phục, PDF xếp đầu với từ khóa có dấu, không dấu và mã. Tìm sâu cho một câu khác xếp thứ hai. Hai tiến trình mới mất 15,142 và 14,013 giây ở lượt sâu đầu. Năm lần lặp lại cùng câu có trung vị 1,397 giây. Đây là số đo một mục thử qua SearchService, không phải số liệu toàn kho.
- Khi trích dẫn, ghi đây là kết quả Windows do người điều phối cung cấp, tách khỏi phần AI tự chạy. Không khẳng định đã nghiệm thu bản mã mới.

## Cách bàn giao trên GitHub

1. Dùng nhánh riêng từ main. Nếu đã có nhánh đang làm, chỉ tiếp tục trên đó khi bạn được giao phụ trách. Khi có người khác đang thực hiện, báo đường dẫn để tránh làm trùng. Không đè thay đổi của nhóm khác. Khi phát hiện chồng tệp, giữ phần độc lập và ghi yêu cầu phối hợp trong PR. Không tự gộp, đóng PR hay triển khai.
2. Khảo sát, tái hiện, làm phần còn thiếu trong phạm vi, chạy kiểm thử, xử lý các lỗi do mình gây ra. Kiểm thử bằng PostgreSQL và dữ liệu cách ly. Không sửa yêu cầu nghiệm thu để biến lỗi thành đạt. Không tạo thay đổi chức năng khi chỉ cần chứng cứ. Nếu mục đã đủ, báo liên kết và lý do, không tạo PR rỗng.
3. Đưa thay đổi và bằng chứng lên chính nhánh đó. Mở PR nháp về main khi có thay đổi có ý nghĩa. Cập nhật sau từng mốc vào mô tả PR hoặc tệp riêng của luồng, gồm mã công việc, phần đã làm, SHA mã và SHA đã thử, lệnh chạy, số đạt/lỗi/chưa chạy và lý do, liên kết CI, giới hạn, cách quay lui và bước tiếp. Không đưa khóa, tài khoản, tên tệp cá nhân hoặc ảnh từ kho thật lên GitHub.
4. Đọc kết quả từng bước CI trên đúng commit. Nếu thiếu môi trường, ghi rõ phần nào chưa chạy và hoàn thành các phần độc lập còn làm được. Chỉ G00 sửa tài liệu tổng, danh mục chung và workflow chung. Kết thúc bằng link PR, phần còn chờ và hướng dẫn kiểm tra sau khi tích hợp.

Ghi mốc bàn giao riêng ở `docs/workstreams/parallel-20261215/ket-qua/G06.md` nếu cần lưu bằng chứng lâu dài. Không sửa tệp của luồng khác.

## Mã tham khảo để đối chiếu

Chỉ xử lý những phần liên quan đến mục tiêu và phạm vi đã giao. Các mã dưới đây giúp tra cứu và ghi nhận việc còn lại.

- Mã chức năng trong danh mục #102 gồm SOURCE-02, SOURCE-03, GATE-04.

- Mã đối chiếu trong kế hoạch gồm KT-010, KT-109, KT-116, U16.

Các PR có thể dùng để đối chiếu gồm #98, #95, #92, #91, #65, #49.
