# G02 · Hiển thị biên nhận và lịch sử tệp

[Kế hoạch và 10 đề bài](../README.md) · [Kiểm tra trên Windows](../Kiem-tra-Windows.md) · [193 chức năng](../193-chuc-nang.csv) · [90 mục kiểm tra](../90-muc-nghiem-thu.csv) · [PR đang làm cho G02](https://github.com/cavoixanh638/kho-tri-thuc/pulls?q=is%3Apr+is%3Aopen+head%3Atask%2Fg02-file-receipt)

**Nếu bạn được giao G02, hãy làm riêng việc này.** Bắt đầu từ bản mới nhất của [main](https://github.com/cavoixanh638/kho-tri-thuc/tree/main). Kiểm tra nhánh và PR của G02 trước để tránh làm trùng. Ghi G02 ở đầu tiêu đề PR để người điều phối tìm được.

Bạn phụ trách riêng luồng G02. Nhánh đề xuất là `task/g02-file-receipt`. Mức ưu tiên P0. Mã G trong tên luồng là ký hiệu phân công, khác với mã báo cáo nghiên cứu trong danh mục.

Làm trực tiếp trên GitHub tại https://github.com/cavoixanh638/kho-tri-thuc bằng môi trường riêng của bạn. Không dùng máy Windows, dữ liệu cá nhân, tài khoản Drive hay thông tin đăng nhập của chủ kho. Không gọi dịch vụ trả phí, không bật Billing, không thay đổi cách tìm mặc định hoặc chức năng Tìm nguồn khác ngoài phạm vi được giao.

Mốc đối chiếu là main tại 486114b472fa03bcc13a69a8cacce259a1340caa, ngày 13/12/2026. Trước khi làm, kiểm tra main và các PR đang mở. Nếu main đã tiến lên, dùng bản mới, kiểm tra chênh lệch và tránh viết lại phần đã có. Đọc AGENTS.md, docs/CURRENT_STATE.md, docs/MASTER_PLAN.md, docs/CAPTURE_AND_ORGANIZE.md, docs/ROADMAP_AND_TESTS.md và docs/REPOSITORY_LAYOUT.md theo phần liên quan. Phân biệt chỉ dẫn hiện hành với ghi chép lịch sử. Danh mục có 193 mã nằm ở https://github.com/cavoixanh638/kho-tri-thuc/blob/b6ad876af5661c7163a2cb3d5944a69c406dcb28/docs/FEATURE_CATALOG_AND_PLAN.md trong PR #102. Không lấy bản nháp làm nhánh nền.

## Mục tiêu và đầu ra

Hiển thị tên tệp, giờ tiếp nhận theo giờ Việt Nam và liên kết đúng mục ở biên nhận, Vừa tiếp nhận và Lịch sử. Phân biệt máy chủ đã nhận với Drive đã xác minh. Làm mới danh sách sau khi có biên nhận, kể cả lô chỉ thành công một phần. Chỉ báo Đã xác minh khi ứng dụng trả trạng thái đó. Lấy riêng phần phát sự kiện knowledge-explorer-changed của CaptureScreen từ PR #102 sau lần gửi thành công. Không làm mất nháp, không gửi lại mục thành công. Dùng dữ liệu phản hồi mô phỏng để làm song song với G01.

## Phạm vi được sửa

apps/web/src/CaptureScreen.tsx, HistoryScreen.tsx, phần CaptureList trong views.tsx, kiểu dữ liệu trong api.ts, kiểu nhận tệp ở các file phụ trợ của CaptureScreen và bộ kiểm thử mới riêng apps/web/tests/file-history*. Không sửa App.tsx, ItemScreen, styles.css, ui.test.mjs, mã máy chủ hoặc tệp kiểm thử dùng chung.

### Hợp đồng đề xuất dùng chung cho G01 và G02

- Giữ các trường biên nhận tải tệp hiện có. Bổ sung capture_id và received_at theo giờ máy chủ, cùng kiểu với biên nhận gửi chữ. Phản hồi cũ thiếu hai trường này vẫn được giao diện hỗ trợ.
- Trong GET /api/v1/captures, bản ghi tệp dùng raw_kind = "file", raw_text là tên tệp đã loại bỏ đường dẫn, original_url rỗng, item_id trỏ tới mục gốc. received_at là giờ tiếp nhận, độc lập với thời gian xác minh Drive. Dữ liệu nhạy cảm và đường dẫn máy không đưa vào phản hồi. Không biến file thành một loại đầu vào mới cho endpoint gửi chữ.
- G01 kiểm bằng phản hồi API thật trên cơ sở dữ liệu thử. G02 dùng mẫu đúng hợp đồng này. G00 kiểm chung trước khi gộp. Nếu phải thay đổi hợp đồng, ghi đề xuất vào PR và báo cho bên còn lại, không sửa nhánh của họ.

## Điều kiện kiểm tra

Kiểm thử cả phản hồi cũ chưa có thời gian và phản hồi mới, tệp trùng tên, ký tự tiếng Việt, nhiều tệp, trạng thái chờ, lỗi, thử lại, đổi ngày lúc nửa đêm, mở đúng ghi chú, giữ nguyên text và link. Khi chạy với máy chủ cũ, không chèn dòng giả để che việc thiếu sự kiện. Ghi rõ phần nào đã kiểm thử mô phỏng, phần nào cần thử chung G01.

Đối chiếu KT-006, KT-011, KT-117, KT-128 · CAP-01/02, NAV-03, PORT-06.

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

Ghi mốc bàn giao riêng ở `docs/workstreams/parallel-20261215/ket-qua/G02.md` nếu cần lưu bằng chứng lâu dài. Không sửa tệp của luồng khác.

## Mã tham khảo để đối chiếu

Chỉ xử lý những phần liên quan đến mục tiêu và phạm vi đã giao. Các mã dưới đây giúp tra cứu và ghi nhận việc còn lại.

- Mã chức năng trong danh mục #102 gồm NAV-04, CAP-02, PORT-06.

- Mã đối chiếu trong kế hoạch gồm KT-006, KT-117, N13.

Các PR có thể dùng để đối chiếu gồm #81, #80, #50.
