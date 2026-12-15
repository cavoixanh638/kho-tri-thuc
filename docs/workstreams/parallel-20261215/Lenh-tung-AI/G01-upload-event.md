# G01 · Ghi lịch sử khi tải tệp

[Kế hoạch và 10 đề bài](../README.md) · [Kiểm tra trên Windows](../Kiem-tra-Windows.md) · [193 chức năng](../193-chuc-nang.csv) · [90 mục kiểm tra](../90-muc-nghiem-thu.csv) · [PR đang làm cho G01](https://github.com/cavoixanh638/kho-tri-thuc/pulls?q=is%3Apr+is%3Aopen+head%3Atask%2Fg01-upload-event)

**Nếu bạn được giao G01, hãy làm riêng việc này.** Bắt đầu từ bản mới nhất của [main](https://github.com/cavoixanh638/kho-tri-thuc/tree/main). Kiểm tra nhánh và PR của G01 trước để tránh làm trùng. Ghi G01 ở đầu tiêu đề PR để người điều phối tìm được.

Bạn phụ trách riêng luồng G01. Nhánh đề xuất là `task/g01-upload-event`. Mức ưu tiên P0. Mã G trong tên luồng là ký hiệu phân công, khác với mã báo cáo nghiên cứu trong danh mục.

Làm trực tiếp trên GitHub tại https://github.com/cavoixanh638/kho-tri-thuc bằng môi trường riêng của bạn. Không dùng máy Windows, dữ liệu cá nhân, tài khoản Drive hay thông tin đăng nhập của chủ kho. Không gọi dịch vụ trả phí, không bật Billing, không thay đổi cách tìm mặc định hoặc chức năng Tìm nguồn khác ngoài phạm vi được giao.

Mốc đối chiếu là main tại 486114b472fa03bcc13a69a8cacce259a1340caa, ngày 13/12/2026. Trước khi làm, kiểm tra main và các PR đang mở. Nếu main đã tiến lên, dùng bản mới, kiểm tra chênh lệch và tránh viết lại phần đã có. Đọc AGENTS.md, docs/CURRENT_STATE.md, docs/MASTER_PLAN.md, docs/CAPTURE_AND_ORGANIZE.md, docs/ROADMAP_AND_TESTS.md và docs/REPOSITORY_LAYOUT.md theo phần liên quan. Phân biệt chỉ dẫn hiện hành với ghi chép lịch sử. Danh mục có 193 mã nằm ở https://github.com/cavoixanh638/kho-tri-thuc/blob/b6ad876af5661c7163a2cb3d5944a69c406dcb28/docs/FEATURE_CATALOG_AND_PLAN.md trong PR #102. Không lấy bản nháp làm nhánh nền.

## Mục tiêu và đầu ra

Sửa lỗi tái hiện trên Windows. Gửi một PDF có tên tiếng Việt từ Gửi vào kho thành công, tệp đọc lại đúng trong Thư viện nhưng Lịch sử và Vừa tiếp nhận không có dòng nào. Mục thử có một Asset, không có CaptureEvent. Kiểm tra ràng buộc hiện chỉ chấp nhận link và text. Một tệp được tiếp nhận thành công cần có đúng một sự kiện với giờ máy chủ. Ghi sự kiện, mục, tệp và tác vụ trong cùng giao dịch, chỉ trả biên nhận sau khi ghi thành công. Không chờ Drive để trả biên nhận. Lỗi worker hoặc gửi lại cùng khóa không được tạo thêm sự kiện. Phân biệt lượt gửi mới với thử lại HTTP. Không tự tạo lịch sử quá khứ khi thiếu bằng chứng. Đề xuất riêng cách nhận diện và bổ sung lượt cũ từ dữ liệu đủ tin cậy, kèm xem trước và đối soát.

## Phạm vi được sửa

apps/backend/storage/uploads.py, ingestion/ (API, mô hình, migration, kiểm thử), các nhánh đọc lịch sử tệp trong catalog/vault.py và tools/backup nếu hợp đồng cần. Mọi đường dẫn ứng dụng phía máy chủ tính từ apps/backend. Dùng tests riêng cho tệp. Không đổi CaptureScreen hay luồng xử lý Drive.

### Hợp đồng đề xuất dùng chung cho G01 và G02

- Giữ các trường biên nhận tải tệp hiện có. Bổ sung capture_id và received_at theo giờ máy chủ, cùng kiểu với biên nhận gửi chữ. Phản hồi cũ thiếu hai trường này vẫn được giao diện hỗ trợ.
- Trong GET /api/v1/captures, bản ghi tệp dùng raw_kind = "file", raw_text là tên tệp đã loại bỏ đường dẫn, original_url rỗng, item_id trỏ tới mục gốc. received_at là giờ tiếp nhận, độc lập với thời gian xác minh Drive. Dữ liệu nhạy cảm và đường dẫn máy không đưa vào phản hồi. Không biến file thành một loại đầu vào mới cho endpoint gửi chữ.
- G01 kiểm bằng phản hồi API thật trên cơ sở dữ liệu thử. G02 dùng mẫu đúng hợp đồng này. G00 kiểm chung trước khi gộp. Nếu phải thay đổi hợp đồng, ghi đề xuất vào PR và báo cho bên còn lại, không sửa nhánh của họ.

## Điều kiện kiểm tra

Kiểm tra gửi một hoặc nhiều tệp, chú thích và tên có dấu, cùng khóa đồng thời, khóa mới, rollback khi lỗi, phân quyền, lọc ngày Việt Nam, lỗi Drive rồi thử lại, link và text cũ. Đối chiếu API lịch sử, nhập/xuất Vault, sao lưu và khôi phục gồm sự kiện tệp, tương thích bản v5 và dữ liệu cũ. Nếu đổi lược đồ, thử migration hai chiều trên bản sao. Nêu giới hạn khi hạ phiên bản đã có sự kiện tệp.

Đối chiếu KT-002, KT-005, KT-006, KT-007, KT-008, KT-011 · NAV-03, CAP-01, GATE-08 · U02, U19, U20.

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

Ghi mốc bàn giao riêng ở `docs/workstreams/parallel-20261215/ket-qua/G01.md` nếu cần lưu bằng chứng lâu dài. Không sửa tệp của luồng khác.

## Mã tham khảo để đối chiếu

Chỉ xử lý những phần liên quan đến mục tiêu và phạm vi đã giao. Các mã dưới đây giúp tra cứu và ghi nhận việc còn lại.

- Mã chức năng trong danh mục #102 gồm NAV-03, CAP-01, GATE-08.

- Mã đối chiếu trong kế hoạch gồm KT-002, KT-005, KT-008, KT-011, U02, U19, U20, U21, N01, N03, N04, N05, N08, N14, N15.
