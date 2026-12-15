# Kho Tri Thức · Bản tổng hợp 10 đề bài

[Trở lại kế hoạch](README.md) · [G01](Lenh-tung-AI/G01-upload-event.md) · [G02](Lenh-tung-AI/G02-file-receipt.md) · [G03](Lenh-tung-AI/G03-workspace-port.md) · [G00](Lenh-tung-AI/G00-catalog-integration.md) · [G04](Lenh-tung-AI/G04-library-10k.md) · [G05](Lenh-tung-AI/G05-deep-search-start.md) · [G06](Lenh-tung-AI/G06-media-viewer.md) · [G07](Lenh-tung-AI/G07-drive-reconcile.md) · [G08](Lenh-tung-AI/G08-organization-quality.md) · [G09](Lenh-tung-AI/G09-source-intake.md)

Dùng bản này để tra cứu chung. Khi giao việc, gửi riêng đường dẫn của từng mã. Nếu hai bản khác nhau sau khi cập nhật, dùng tệp đề bài riêng của mã đó.

---

# G01 · Ghi lịch sử khi tải tệp

[Kế hoạch và 10 đề bài](README.md) · [Kiểm tra trên Windows](Kiem-tra-Windows.md) · [193 chức năng](193-chuc-nang.csv) · [90 mục kiểm tra](90-muc-nghiem-thu.csv) · [PR đang làm cho G01](https://github.com/cavoixanh638/kho-tri-thuc/pulls?q=is%3Apr+is%3Aopen+head%3Atask%2Fg01-upload-event)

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

---

# G02 · Hiển thị biên nhận và lịch sử tệp

[Kế hoạch và 10 đề bài](README.md) · [Kiểm tra trên Windows](Kiem-tra-Windows.md) · [193 chức năng](193-chuc-nang.csv) · [90 mục kiểm tra](90-muc-nghiem-thu.csv) · [PR đang làm cho G02](https://github.com/cavoixanh638/kho-tri-thuc/pulls?q=is%3Apr+is%3Aopen+head%3Atask%2Fg02-file-receipt)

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

---

# G03 · Đưa phần giao diện hữu ích của PR #102 sang main mới

[Kế hoạch và 10 đề bài](README.md) · [Kiểm tra trên Windows](Kiem-tra-Windows.md) · [193 chức năng](193-chuc-nang.csv) · [90 mục kiểm tra](90-muc-nghiem-thu.csv) · [PR đang làm cho G03](https://github.com/cavoixanh638/kho-tri-thuc/pulls?q=is%3Apr+is%3Aopen+head%3Atask%2Fg03-workspace-port)

**Nếu bạn được giao G03, hãy làm riêng việc này.** Bắt đầu từ bản mới nhất của [main](https://github.com/cavoixanh638/kho-tri-thuc/tree/main). Kiểm tra nhánh và PR của G03 trước để tránh làm trùng. Ghi G03 ở đầu tiêu đề PR để người điều phối tìm được.

Bạn phụ trách riêng luồng G03. Nhánh đề xuất là `task/g03-workspace-port`. Mức ưu tiên P0. Mã G trong tên luồng là ký hiệu phân công, khác với mã báo cáo nghiên cứu trong danh mục.

Làm trực tiếp trên GitHub tại https://github.com/cavoixanh638/kho-tri-thuc bằng môi trường riêng của bạn. Không dùng máy Windows, dữ liệu cá nhân, tài khoản Drive hay thông tin đăng nhập của chủ kho. Không gọi dịch vụ trả phí, không bật Billing, không thay đổi cách tìm mặc định hoặc chức năng Tìm nguồn khác ngoài phạm vi được giao.

Mốc đối chiếu là main tại 486114b472fa03bcc13a69a8cacce259a1340caa, ngày 13/12/2026. Trước khi làm, kiểm tra main và các PR đang mở. Nếu main đã tiến lên, dùng bản mới, kiểm tra chênh lệch và tránh viết lại phần đã có. Đọc AGENTS.md, docs/CURRENT_STATE.md, docs/MASTER_PLAN.md, docs/CAPTURE_AND_ORGANIZE.md, docs/ROADMAP_AND_TESTS.md và docs/REPOSITORY_LAYOUT.md theo phần liên quan. Phân biệt chỉ dẫn hiện hành với ghi chép lịch sử. Danh mục có 193 mã nằm ở https://github.com/cavoixanh638/kho-tri-thuc/blob/b6ad876af5661c7163a2cb3d5944a69c406dcb28/docs/FEATURE_CATALOG_AND_PLAN.md trong PR #102. Không lấy bản nháp làm nhánh nền.

## Mục tiêu và đầu ra

PR #102 trên b6ad876 chứa toàn bộ #101 và thêm 20 commit. Nhánh này dựa trên rc/windows-20261125, thiếu 91 commit so với main lúc lập kế hoạch. Tạo nhánh mới từ main, rà từng thay đổi sản phẩm theo cụm, mang sang phần đã kiểm được. Ưu tiên giữ nguyên cây khi mở bài, thao tác bàn phím, đổi độ rộng, đóng mở nhánh, tab và khôi phục nháp. Kiểm tra riêng trình soạn, xem trước, cột thư viện và tô sáng tìm kiếm. Lập danh sách phần đã chuyển và phần còn thiếu, không nhập đè bản cũ. Chỉ lắng nghe knowledge-explorer-changed khi chưa có G02. Không gộp hoặc đóng #101, #102.

## Phạm vi được sửa

Phần mã giao diện và navigation_api.py, test_navigation.py của PR #102, ngoại trừ CaptureScreen.tsx do G02 phụ trách. Sở hữu App.tsx, ItemScreen.tsx, cây thư mục, tab, soạn thảo, LibraryScreen, SearchScreen, styles.css, các tệp kiểm thử giao diện cũ mà #102 đã sửa, tools/smoke/knowledge_journeys.mjs, p15_accessibility.mjs, preview_capture.mjs. Phần tài liệu tổng hợp, quy tắc danh mục và workflow do G00 phụ trách.

## Điều kiện kiểm tra

So ba phía với d1e47e8, đặc biệt SearchScreen.tsx, styles.css, ui.test.mjs và knowledge_journeys.mjs. Giữ tìm mặc định, Tìm nguồn khác và nhập chi tiết. Build TypeScript, chạy bộ DOM, bài J7, 13 hành trình trình duyệt, 104 thao tác bàn phím và 4 độ rộng. Kiểm tra đổi tài khoản, cuộn, bàn phím tiếng Việt, không mất bản nháp. Có ảnh từ dữ liệu mẫu. CI cũ của #102 đã đạt ở lần 45740755246, cần chứng cứ mới trên main.

Đối chiếu PR #101, #102 · KT-115, KT-118, KT-122 đến KT-125, KT-128 · WS, TREE, EDIT, VIEW, NAV, SEARCH-04, GATE-01/02.

## Cách bàn giao trên GitHub

1. Dùng nhánh riêng từ main. Nếu đã có nhánh đang làm, chỉ tiếp tục trên đó khi bạn được giao phụ trách. Khi có người khác đang thực hiện, báo đường dẫn để tránh làm trùng. Không đè thay đổi của nhóm khác. Khi phát hiện chồng tệp, giữ phần độc lập và ghi yêu cầu phối hợp trong PR. Không tự gộp, đóng PR hay triển khai.
2. Khảo sát, tái hiện, làm phần còn thiếu trong phạm vi, chạy kiểm thử, xử lý các lỗi do mình gây ra. Kiểm thử bằng PostgreSQL và dữ liệu cách ly. Không sửa yêu cầu nghiệm thu để biến lỗi thành đạt. Không tạo thay đổi chức năng khi chỉ cần chứng cứ. Nếu mục đã đủ, báo liên kết và lý do, không tạo PR rỗng.
3. Đưa thay đổi và bằng chứng lên chính nhánh đó. Mở PR nháp về main khi có thay đổi có ý nghĩa. Cập nhật sau từng mốc vào mô tả PR hoặc tệp riêng của luồng, gồm mã công việc, phần đã làm, SHA mã và SHA đã thử, lệnh chạy, số đạt/lỗi/chưa chạy và lý do, liên kết CI, giới hạn, cách quay lui và bước tiếp. Không đưa khóa, tài khoản, tên tệp cá nhân hoặc ảnh từ kho thật lên GitHub.
4. Đọc kết quả từng bước CI trên đúng commit. Nếu thiếu môi trường, ghi rõ phần nào chưa chạy và hoàn thành các phần độc lập còn làm được. Chỉ G00 sửa tài liệu tổng, danh mục chung và workflow chung. Kết thúc bằng link PR, phần còn chờ và hướng dẫn kiểm tra sau khi tích hợp.

Ghi mốc bàn giao riêng ở `docs/workstreams/parallel-20261215/ket-qua/G03.md` nếu cần lưu bằng chứng lâu dài. Không sửa tệp của luồng khác.

## Mã tham khảo để đối chiếu

Chỉ xử lý những phần liên quan đến mục tiêu và phạm vi đã giao. Các mã dưới đây giúp tra cứu và ghi nhận việc còn lại.

- Mã chức năng trong danh mục #102 gồm WS-01, WS-02, WS-03, WS-04, WS-05, WS-06, WS-07, WS-08, WS-10, TREE-05, TREE-06, TREE-07, TREE-08, TREE-09, EDIT-04, EDIT-09, EDIT-10, EDIT-15, EDIT-16, VIEW-04, VIEW-14, NAV-01, NAV-02, SEARCH-04, GATE-01.

- Mã đối chiếu trong kế hoạch gồm KT-115, KT-118, KT-122, KT-123, KT-124, KT-125.

Các PR có thể dùng để đối chiếu gồm #102, #101, #73, #70, #67, #66, #64, #61, #60, #59, #58, #56, #53, #52, #51.

So với điểm tách nhánh d1e47e8, năm tệp sau có thay đổi ở cả hai phía. Cần kiểm tra nội dung thực tế của từng tệp.

- apps/web/src/SearchScreen.tsx
- apps/web/src/styles.css
- apps/web/tests/ui.test.mjs
- docs/README.md
- tools/smoke/knowledge_journeys.mjs

---

# G00 · Đối chiếu kế hoạch và điều phối tích hợp

[Kế hoạch và 10 đề bài](README.md) · [Kiểm tra trên Windows](Kiem-tra-Windows.md) · [193 chức năng](193-chuc-nang.csv) · [90 mục kiểm tra](90-muc-nghiem-thu.csv) · [PR đang làm cho G00](https://github.com/cavoixanh638/kho-tri-thuc/pulls?q=is%3Apr+is%3Aopen+head%3Atask%2Fg00-catalog-integration)

**Nếu bạn được giao G00, hãy làm riêng việc này.** Bắt đầu từ bản mới nhất của [main](https://github.com/cavoixanh638/kho-tri-thuc/tree/main). Kiểm tra nhánh và PR của G00 trước để tránh làm trùng. Ghi G00 ở đầu tiêu đề PR để người điều phối tìm được.

Bạn phụ trách riêng luồng G00. Nhánh đề xuất là `task/g00-catalog-integration`. Mức ưu tiên P0. Mã G trong tên luồng là ký hiệu phân công, khác với mã báo cáo nghiên cứu trong danh mục.

Làm trực tiếp trên GitHub tại https://github.com/cavoixanh638/kho-tri-thuc bằng môi trường riêng của bạn. Không dùng máy Windows, dữ liệu cá nhân, tài khoản Drive hay thông tin đăng nhập của chủ kho. Không gọi dịch vụ trả phí, không bật Billing, không thay đổi cách tìm mặc định hoặc chức năng Tìm nguồn khác ngoài phạm vi được giao.

Mốc đối chiếu là main tại 486114b472fa03bcc13a69a8cacce259a1340caa, ngày 13/12/2026. Trước khi làm, kiểm tra main và các PR đang mở. Nếu main đã tiến lên, dùng bản mới, kiểm tra chênh lệch và tránh viết lại phần đã có. Đọc AGENTS.md, docs/CURRENT_STATE.md, docs/MASTER_PLAN.md, docs/CAPTURE_AND_ORGANIZE.md, docs/ROADMAP_AND_TESTS.md và docs/REPOSITORY_LAYOUT.md theo phần liên quan. Phân biệt chỉ dẫn hiện hành với ghi chép lịch sử. Danh mục có 193 mã nằm ở https://github.com/cavoixanh638/kho-tri-thuc/blob/b6ad876af5661c7163a2cb3d5944a69c406dcb28/docs/FEATURE_CATALOG_AND_PLAN.md trong PR #102. Không lấy bản nháp làm nhánh nền.

## Mục tiêu và đầu ra

Đọc main mới nhất, issue #90, #96 và PR mở. Đợt kiểm kê ngày 13/12 có 68 PR mở. Phân loại thay đổi đã có trong main, còn thiếu, cần giữ để nghiên cứu hoặc được nhánh khác kế thừa. #102 kế thừa #101, không ghép riêng hai nhánh. Lấy đúng danh mục 193 ID của #102 ở b6ad876 cùng 94 đề xuất và bài kiểm tra liên kết. Đối chiếu từng mục với main và bằng chứng mới. Không sao chép nguyên trạng thái từ nhánh cũ, không lấy con số 176 trong tiêu đề làm chuẩn. Tách kế hoạch, mã có sẵn, kiểm thử và bản đang chạy. Giữ nguyên cổng kiểm thử mới của main khi tích hợp quy tắc danh mục. Lập bảng người phụ trách và PR cho từng luồng, ghi NEXT nếu chưa có người làm.

## Phạm vi được sửa

Chỉ G00 ghi docs/CURRENT_STATE.md, docs/FEATURE_CATALOG_AND_PLAN.md, docs/README.md, README.md, docs/operations/*.md, tài liệu tổng hợp, mẫu PR, tools/smoke/feature_catalog_contract.mjs và .github/workflows/smoke.yml khi cần. Không lấy mã tính năng của nhóm khác để sửa song song. Khi cần tích hợp thành nhánh thử riêng, ghi rõ cha và PR nguồn. Không tự gộp vào main.

## Điều kiện kiểm tra

Kiểm đủ 193 ID, 17 nhóm, 94 đề xuất, không bỏ mục hoãn. Đối chiếu 68 PR tại thời điểm bàn giao và thay đổi sau đó. Kiểm liên kết và chạy node tools/smoke/feature_catalog_contract.mjs khi đã đưa đúng công cụ về. Ghi riêng bằng chứng Windows do người dùng cung cấp. Cập nhật hướng dẫn cũ còn ghi chưa tải PDF, giữ lịch sử thử chỉ đọc. Khi đã có PR, kiểm giao nhau G01 + G02, rồi với G03, các PR còn lại độc lập theo phạm vi. Chỉ kết luận khi đọc kết quả từng bước, kể cả ca bỏ qua. Không đóng PR hay issue cũ thay người dùng.

Đối chiếu G00 · GATE-01 đến GATE-09 · KT-114/128/130 · G1–G5.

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

Ghi mốc bàn giao riêng ở `docs/workstreams/parallel-20261215/ket-qua/G00.md` nếu cần lưu bằng chứng lâu dài. Không sửa tệp của luồng khác.

## Mã tham khảo để đối chiếu

Chỉ xử lý những phần liên quan đến mục tiêu và phạm vi đã giao. Các mã dưới đây giúp tra cứu và ghi nhận việc còn lại.

- Mã chức năng trong danh mục #102 gồm GATE-09.

- Mã đối chiếu trong kế hoạch gồm KT-001, KT-114, KT-128, KT-130, G1, G2, G3, G4, G5.

Các PR có thể dùng để đối chiếu gồm #88, #86, #84, #82, #79, #78, #77, #76, #69, #62, #54, #47, #46, #45, #44, #43, #42, #41, #40, #39, #38, #37, #36, #35, #34, #33, #32, #31, #30.

So với điểm tách nhánh d1e47e8, năm tệp sau có thay đổi ở cả hai phía. Cần kiểm tra nội dung thực tế của từng tệp.

- apps/web/src/SearchScreen.tsx
- apps/web/src/styles.css
- apps/web/tests/ui.test.mjs
- docs/README.md
- tools/smoke/knowledge_journeys.mjs

---

# G04 · Đo và tối ưu thư viện 10.000 mục

[Kế hoạch và 10 đề bài](README.md) · [Kiểm tra trên Windows](Kiem-tra-Windows.md) · [193 chức năng](193-chuc-nang.csv) · [90 mục kiểm tra](90-muc-nghiem-thu.csv) · [PR đang làm cho G04](https://github.com/cavoixanh638/kho-tri-thuc/pulls?q=is%3Apr+is%3Aopen+head%3Atask%2Fg04-library-10k)

**Nếu bạn được giao G04, hãy làm riêng việc này.** Bắt đầu từ bản mới nhất của [main](https://github.com/cavoixanh638/kho-tri-thuc/tree/main). Kiểm tra nhánh và PR của G04 trước để tránh làm trùng. Ghi G04 ở đầu tiêu đề PR để người điều phối tìm được.

Bạn phụ trách riêng luồng G04. Nhánh đề xuất là `task/g04-library-10k`. Mức ưu tiên P1. Mã G trong tên luồng là ký hiệu phân công, khác với mã báo cáo nghiên cứu trong danh mục.

Làm trực tiếp trên GitHub tại https://github.com/cavoixanh638/kho-tri-thuc bằng môi trường riêng của bạn. Không dùng máy Windows, dữ liệu cá nhân, tài khoản Drive hay thông tin đăng nhập của chủ kho. Không gọi dịch vụ trả phí, không bật Billing, không thay đổi cách tìm mặc định hoặc chức năng Tìm nguồn khác ngoài phạm vi được giao.

Mốc đối chiếu là main tại 486114b472fa03bcc13a69a8cacce259a1340caa, ngày 13/12/2026. Trước khi làm, kiểm tra main và các PR đang mở. Nếu main đã tiến lên, dùng bản mới, kiểm tra chênh lệch và tránh viết lại phần đã có. Đọc AGENTS.md, docs/CURRENT_STATE.md, docs/MASTER_PLAN.md, docs/CAPTURE_AND_ORGANIZE.md, docs/ROADMAP_AND_TESTS.md và docs/REPOSITORY_LAYOUT.md theo phần liên quan. Phân biệt chỉ dẫn hiện hành với ghi chép lịch sử. Danh mục có 193 mã nằm ở https://github.com/cavoixanh638/kho-tri-thuc/blob/b6ad876af5661c7163a2cb3d5944a69c406dcb28/docs/FEATURE_CATALOG_AND_PLAN.md trong PR #102. Không lấy bản nháp làm nhánh nền.

## Mục tiêu và đầu ra

Đọc issue #90 và đối chiếu PR #89, #93, #94 với mã hiện hành. Tạo PostgreSQL thử, 10.000 mục văn bản và 1.000 chủ đề. Đo trang đầu, giữa, cuối, có và không lọc, đầu phiên và khi đã chạy nhiều lần. Tách SQL, tải trước quan hệ, dựng phản hồi và tổng thời gian. Đo 30–100 truy vấn gồm mã, từ thông dụng và từ hiếm. Chỉ tối ưu phần danh sách có số đo chứng minh, đề xuất riêng nếu cần chỉ mục hay sửa phần tìm kiếm.

## Phạm vi được sửa

Phần liệt kê và phân trang của apps/backend/catalog/api.py, explorer.py, explorer_api.py. Tạo kịch bản và báo cáo riêng trong evals/library-10k/. Có thể đo SearchService qua API hiện có, không sửa search/, giao diện, migration hay workflow.

## Điều kiện kiểm tra

Báo số mẫu, trung vị, P95 theo thứ tự gần nhất, EXPLAIN ANALYZE BUFFERS trên cơ sở dữ liệu thử. So UUID, quyền truy cập, số dòng, thứ tự, ghi chú xuất hiện ở nhiều thư mục, trang cuối, không mất hoặc lặp. Chạy đối chứng trước và sau, các bài 86 truy vấn liên quan và khôi phục. Không tự đặt ngưỡng nghiệm thu hoặc đóng issue.

Đối chiếu Issue #90 · KT-104, KT-114, KT-122, KT-128 · GATE-03 · G2, G4.

## Cách bàn giao trên GitHub

1. Dùng nhánh riêng từ main. Nếu đã có nhánh đang làm, chỉ tiếp tục trên đó khi bạn được giao phụ trách. Khi có người khác đang thực hiện, báo đường dẫn để tránh làm trùng. Không đè thay đổi của nhóm khác. Khi phát hiện chồng tệp, giữ phần độc lập và ghi yêu cầu phối hợp trong PR. Không tự gộp, đóng PR hay triển khai.
2. Khảo sát, tái hiện, làm phần còn thiếu trong phạm vi, chạy kiểm thử, xử lý các lỗi do mình gây ra. Kiểm thử bằng PostgreSQL và dữ liệu cách ly. Không sửa yêu cầu nghiệm thu để biến lỗi thành đạt. Không tạo thay đổi chức năng khi chỉ cần chứng cứ. Nếu mục đã đủ, báo liên kết và lý do, không tạo PR rỗng.
3. Đưa thay đổi và bằng chứng lên chính nhánh đó. Mở PR nháp về main khi có thay đổi có ý nghĩa. Cập nhật sau từng mốc vào mô tả PR hoặc tệp riêng của luồng, gồm mã công việc, phần đã làm, SHA mã và SHA đã thử, lệnh chạy, số đạt/lỗi/chưa chạy và lý do, liên kết CI, giới hạn, cách quay lui và bước tiếp. Không đưa khóa, tài khoản, tên tệp cá nhân hoặc ảnh từ kho thật lên GitHub.
4. Đọc kết quả từng bước CI trên đúng commit. Nếu thiếu môi trường, ghi rõ phần nào chưa chạy và hoàn thành các phần độc lập còn làm được. Chỉ G00 sửa tài liệu tổng, danh mục chung và workflow chung. Kết thúc bằng link PR, phần còn chờ và hướng dẫn kiểm tra sau khi tích hợp.

Ghi mốc bàn giao riêng ở `docs/workstreams/parallel-20261215/ket-qua/G04.md` nếu cần lưu bằng chứng lâu dài. Không sửa tệp của luồng khác.

## Mã tham khảo để đối chiếu

Chỉ xử lý những phần liên quan đến mục tiêu và phạm vi đã giao. Các mã dưới đây giúp tra cứu và ghi nhận việc còn lại.

- Mã chức năng trong danh mục #102 gồm SEARCH-01, SEARCH-02, GATE-03.

- Mã đối chiếu trong kế hoạch gồm KT-104, U07, U17.

Các PR có thể dùng để đối chiếu gồm #94, #93, #89, #87, #74, #48.

---

# G05 · Rút ngắn lượt Tìm nguồn khác đầu tiên

[Kế hoạch và 10 đề bài](README.md) · [Kiểm tra trên Windows](Kiem-tra-Windows.md) · [193 chức năng](193-chuc-nang.csv) · [90 mục kiểm tra](90-muc-nghiem-thu.csv) · [PR đang làm cho G05](https://github.com/cavoixanh638/kho-tri-thuc/pulls?q=is%3Apr+is%3Aopen+head%3Atask%2Fg05-deep-search-start)

**Nếu bạn được giao G05, hãy làm riêng việc này.** Bắt đầu từ bản mới nhất của [main](https://github.com/cavoixanh638/kho-tri-thuc/tree/main). Kiểm tra nhánh và PR của G05 trước để tránh làm trùng. Ghi G05 ở đầu tiêu đề PR để người điều phối tìm được.

Bạn phụ trách riêng luồng G05. Nhánh đề xuất là `task/g05-deep-search-start`. Mức ưu tiên P1. Mã G trong tên luồng là ký hiệu phân công, khác với mã báo cáo nghiên cứu trong danh mục.

Làm trực tiếp trên GitHub tại https://github.com/cavoixanh638/kho-tri-thuc bằng môi trường riêng của bạn. Không dùng máy Windows, dữ liệu cá nhân, tài khoản Drive hay thông tin đăng nhập của chủ kho. Không gọi dịch vụ trả phí, không bật Billing, không thay đổi cách tìm mặc định hoặc chức năng Tìm nguồn khác ngoài phạm vi được giao.

Mốc đối chiếu là main tại 486114b472fa03bcc13a69a8cacce259a1340caa, ngày 13/12/2026. Trước khi làm, kiểm tra main và các PR đang mở. Nếu main đã tiến lên, dùng bản mới, kiểm tra chênh lệch và tránh viết lại phần đã có. Đọc AGENTS.md, docs/CURRENT_STATE.md, docs/MASTER_PLAN.md, docs/CAPTURE_AND_ORGANIZE.md, docs/ROADMAP_AND_TESTS.md và docs/REPOSITORY_LAYOUT.md theo phần liên quan. Phân biệt chỉ dẫn hiện hành với ghi chép lịch sử. Danh mục có 193 mã nằm ở https://github.com/cavoixanh638/kho-tri-thuc/blob/b6ad876af5661c7163a2cb3d5944a69c406dcb28/docs/FEATURE_CATALOG_AND_PLAN.md trong PR #102. Không lấy bản nháp làm nhánh nền.

## Mục tiêu và đầu ra

Trên hai lần mở tiến trình thử riêng có mô hình cục bộ, lượt tìm sâu đầu mất 15,142 và 14,013 giây. Năm lượt lặp cùng câu có trung vị 1,397 giây. Đây là số đo một trường hợp, chưa xác định nguyên nhân. Tách thời gian nạp mô hình, đọc hoặc tạo chỉ mục, xử lý truy vấn và xếp hạng. Thử tối ưu có thể hoàn tác. Không tự tải mô hình qua mạng, không bật AI trả phí, không đẩy thời gian chờ từ tìm kiếm sang lúc khởi động mà thiếu số liệu.

## Phạm vi được sửa

apps/backend/search/deep_*.py, bộ kiểm thử tương ứng mới và evals/deep-start/. Chỉ đo qua SearchService với API hiện tại. Không sửa thao tác khởi động Windows, kết quả mặc định, thủ tục lọc người dùng, màn hình hay tập đáp án chuẩn.

## Điều kiện kiểm tra

Đo nhiều tiến trình mới, chỉ mục có sẵn hoặc tạo lại, cùng câu và câu khác, bộ nhớ, thời gian khởi động. Kiểm tra đổi người dùng, sửa và xóa ghi chú, cập nhật chỉ mục, thiếu mô hình. Dùng hướng dẫn evals/vietnamese-journeys/public-fusion/TIM_SAU_NGOAI_TUYEN.md. Nếu đủ mô hình chạy lại 1.000 câu, xác nhận kết quả mặc định khớp bản đối chứng ở cả 1.000 truy vấn, so số câu tìm thấy đúng nguồn trong năm gợi ý đầu với mốc 920/940, 19 câu có đáp án “Không”, 60 câu rút nguồn, liệt kê câu tăng và mất. Nếu thiếu mô hình, vẫn bàn giao phép đo chạy được và ghi rõ phần chờ, không hạ chuẩn.

Đối chiếu KT-104, KT-128 · SEARCH-01/03/05, GATE-07 · G3.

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

Ghi mốc bàn giao riêng ở `docs/workstreams/parallel-20261215/ket-qua/G05.md` nếu cần lưu bằng chứng lâu dài. Không sửa tệp của luồng khác.

## Mã tham khảo để đối chiếu

Chỉ xử lý những phần liên quan đến mục tiêu và phạm vi đã giao. Các mã dưới đây giúp tra cứu và ghi nhận việc còn lại.

- Mã chức năng trong danh mục #102 gồm SEARCH-03.

---

# G06 · Kiểm tra trình xem PDF, âm thanh và video

[Kế hoạch và 10 đề bài](README.md) · [Kiểm tra trên Windows](Kiem-tra-Windows.md) · [193 chức năng](193-chuc-nang.csv) · [90 mục kiểm tra](90-muc-nghiem-thu.csv) · [PR đang làm cho G06](https://github.com/cavoixanh638/kho-tri-thuc/pulls?q=is%3Apr+is%3Aopen+head%3Atask%2Fg06-media-viewer)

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

---

# G07 · Đối soát Drive khi mất mạng hoặc đổi quyền

[Kế hoạch và 10 đề bài](README.md) · [Kiểm tra trên Windows](Kiem-tra-Windows.md) · [193 chức năng](193-chuc-nang.csv) · [90 mục kiểm tra](90-muc-nghiem-thu.csv) · [PR đang làm cho G07](https://github.com/cavoixanh638/kho-tri-thuc/pulls?q=is%3Apr+is%3Aopen+head%3Atask%2Fg07-drive-reconcile)

**Nếu bạn được giao G07, hãy làm riêng việc này.** Bắt đầu từ bản mới nhất của [main](https://github.com/cavoixanh638/kho-tri-thuc/tree/main). Kiểm tra nhánh và PR của G07 trước để tránh làm trùng. Ghi G07 ở đầu tiêu đề PR để người điều phối tìm được.

Bạn phụ trách riêng luồng G07. Nhánh đề xuất là `task/g07-drive-reconcile`. Mức ưu tiên P1. Mã G trong tên luồng là ký hiệu phân công, khác với mã báo cáo nghiên cứu trong danh mục.

Làm trực tiếp trên GitHub tại https://github.com/cavoixanh638/kho-tri-thuc bằng môi trường riêng của bạn. Không dùng máy Windows, dữ liệu cá nhân, tài khoản Drive hay thông tin đăng nhập của chủ kho. Không gọi dịch vụ trả phí, không bật Billing, không thay đổi cách tìm mặc định hoặc chức năng Tìm nguồn khác ngoài phạm vi được giao.

Mốc đối chiếu là main tại 486114b472fa03bcc13a69a8cacce259a1340caa, ngày 13/12/2026. Trước khi làm, kiểm tra main và các PR đang mở. Nếu main đã tiến lên, dùng bản mới, kiểm tra chênh lệch và tránh viết lại phần đã có. Đọc AGENTS.md, docs/CURRENT_STATE.md, docs/MASTER_PLAN.md, docs/CAPTURE_AND_ORGANIZE.md, docs/ROADMAP_AND_TESTS.md và docs/REPOSITORY_LAYOUT.md theo phần liên quan. Phân biệt chỉ dẫn hiện hành với ghi chép lịch sử. Danh mục có 193 mã nằm ở https://github.com/cavoixanh638/kho-tri-thuc/blob/b6ad876af5661c7163a2cb3d5944a69c406dcb28/docs/FEATURE_CATALOG_AND_PLAN.md trong PR #102. Không lấy bản nháp làm nhánh nền.

## Mục tiêu và đầu ra

Đọc thay đổi đã có ở #103. Đối chiếu những gì đã có trước khi viết thêm. Xem xét trường hợp Drive ngắt sau khi đã nhận tệp, thiếu checksum, hết quyền, tệp chuyển thư mục, đổi tên, thay nội dung, mất quyền đọc hoặc tác vụ cũ hoàn tất sau tác vụ mới. Mô phỏng bằng Drive giả trên PostgreSQL riêng. Xác định đúng khi nào cần xác minh lại và khi nào chỉ đổi thông tin tệp. Chỉ sửa chỗ có bằng chứng sai.

## Phạm vi được sửa

apps/backend/storage/reconcile.py, service.py, drive.py, oauth.py, upload_job.py và bài thử mới trong storage/test_drive_recovery_*.py. Không sửa uploads.py, schema, tệp giao diện, công cụ sao lưu, bộ nhớ đệm PDF hoặc API trình xem.

## Điều kiện kiểm tra

Kiểm tra không nhân tệp sau timeout, không xóa bản chờ nếu chưa chắc chắn, không ghi đè kết quả mới, không mất giờ nhận, ghi chú hay nhóm. Kiểm tra trạng thái hiển thị và khả năng xử lý lại sau nối mạng. Đảm bảo quyền tối thiểu, không gọi tài khoản thật. Tách lỗi của nhà cung cấp khỏi lỗi logic. Nêu ca đã được #103 kiểm để không lặp lại.

Đối chiếu KT-003 đến KT-005, KT-007, KT-009, KT-106 · U01, U03, U04, U15, U19, U20 · GATE-04/08.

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

Ghi mốc bàn giao riêng ở `docs/workstreams/parallel-20261215/ket-qua/G07.md` nếu cần lưu bằng chứng lâu dài. Không sửa tệp của luồng khác.

## Mã tham khảo để đối chiếu

Chỉ xử lý những phần liên quan đến mục tiêu và phạm vi đã giao. Các mã dưới đây giúp tra cứu và ghi nhận việc còn lại.

- Mã đối chiếu trong kế hoạch gồm KT-003, KT-004, KT-007, KT-009, KT-106, U01, U03, U04, U15, N02.

Các PR có thể dùng để đối chiếu gồm #75, #63, #11, #4.

---

# G08 · Đo chất lượng tự xếp nhóm và gợi ý liên quan

[Kế hoạch và 10 đề bài](README.md) · [Kiểm tra trên Windows](Kiem-tra-Windows.md) · [193 chức năng](193-chuc-nang.csv) · [90 mục kiểm tra](90-muc-nghiem-thu.csv) · [PR đang làm cho G08](https://github.com/cavoixanh638/kho-tri-thuc/pulls?q=is%3Apr+is%3Aopen+head%3Atask%2Fg08-organization-quality)

**Nếu bạn được giao G08, hãy làm riêng việc này.** Bắt đầu từ bản mới nhất của [main](https://github.com/cavoixanh638/kho-tri-thuc/tree/main). Kiểm tra nhánh và PR của G08 trước để tránh làm trùng. Ghi G08 ở đầu tiêu đề PR để người điều phối tìm được.

Bạn phụ trách riêng luồng G08. Nhánh đề xuất là `task/g08-organization-quality`. Mức ưu tiên P1. Mã G trong tên luồng là ký hiệu phân công, khác với mã báo cáo nghiên cứu trong danh mục.

Làm trực tiếp trên GitHub tại https://github.com/cavoixanh638/kho-tri-thuc bằng môi trường riêng của bạn. Không dùng máy Windows, dữ liệu cá nhân, tài khoản Drive hay thông tin đăng nhập của chủ kho. Không gọi dịch vụ trả phí, không bật Billing, không thay đổi cách tìm mặc định hoặc chức năng Tìm nguồn khác ngoài phạm vi được giao.

Mốc đối chiếu là main tại 486114b472fa03bcc13a69a8cacce259a1340caa, ngày 13/12/2026. Trước khi làm, kiểm tra main và các PR đang mở. Nếu main đã tiến lên, dùng bản mới, kiểm tra chênh lệch và tránh viết lại phần đã có. Đọc AGENTS.md, docs/CURRENT_STATE.md, docs/MASTER_PLAN.md, docs/CAPTURE_AND_ORGANIZE.md, docs/ROADMAP_AND_TESTS.md và docs/REPOSITORY_LAYOUT.md theo phần liên quan. Phân biệt chỉ dẫn hiện hành với ghi chép lịch sử. Danh mục có 193 mã nằm ở https://github.com/cavoixanh638/kho-tri-thuc/blob/b6ad876af5661c7163a2cb3d5944a69c406dcb28/docs/FEATURE_CATALOG_AND_PLAN.md trong PR #102. Không lấy bản nháp làm nhánh nền.

## Mục tiêu và đầu ra

Đối chiếu các bộ đã đo. Bộ 40 mục tạo mẫu chưa phải dữ liệu do người dùng gán nhãn. Trên bộ 36 bài từng có 16 bài cần thêm hoặc bỏ nhãn. Tạo quy trình đánh giá mù trên 30–50 nội dung Việt độc lập, dùng nguồn công khai hợp lệ có đường dẫn, thời điểm, quyền sử dụng. Không tự bịa nội dung hoặc nhãn rồi gọi là xác nhận của người dùng. Nếu thiếu nhãn độc lập, bàn giao phiếu chấm trống và phép đo trên phần đã có nhãn hợp lệ. Không yêu cầu truy cập kho cá nhân.

## Phạm vi được sửa

evals/organization/independent/, apps/backend/catalog/organization*.py và kiểm thử mới tương ứng. Không sửa SearchService, giao diện, taxonomy của người dùng, mô hình dữ liệu hay bộ chuẩn tìm kiếm chính thức.

## Điều kiện kiểm tra

Tách dữ liệu chỉnh thuật toán và kiểm tra. Đo đúng trên số tự gán, độ bao phủ, gán nhầm dự án, số bài cần sửa, số lượt sửa, tỷ lệ chưa phân loại, gợi ý liên quan đúng trong năm mục đầu. Kiểm tra nhãn đã ghim, đã bỏ, quyết định thủ công và hoàn tác. Chỉ thay quy tắc khi có cải thiện trên dữ liệu kiểm định độc lập. Báo riêng phần cần người dùng chấm.

Đối chiếu KT-103, KT-107, KT-110, KT-129 · ORG-01/02/08, LINK-04, GATE-07 · U06, U22, U23.

## Cách bàn giao trên GitHub

1. Dùng nhánh riêng từ main. Nếu đã có nhánh đang làm, chỉ tiếp tục trên đó khi bạn được giao phụ trách. Khi có người khác đang thực hiện, báo đường dẫn để tránh làm trùng. Không đè thay đổi của nhóm khác. Khi phát hiện chồng tệp, giữ phần độc lập và ghi yêu cầu phối hợp trong PR. Không tự gộp, đóng PR hay triển khai.
2. Khảo sát, tái hiện, làm phần còn thiếu trong phạm vi, chạy kiểm thử, xử lý các lỗi do mình gây ra. Kiểm thử bằng PostgreSQL và dữ liệu cách ly. Không sửa yêu cầu nghiệm thu để biến lỗi thành đạt. Không tạo thay đổi chức năng khi chỉ cần chứng cứ. Nếu mục đã đủ, báo liên kết và lý do, không tạo PR rỗng.
3. Đưa thay đổi và bằng chứng lên chính nhánh đó. Mở PR nháp về main khi có thay đổi có ý nghĩa. Cập nhật sau từng mốc vào mô tả PR hoặc tệp riêng của luồng, gồm mã công việc, phần đã làm, SHA mã và SHA đã thử, lệnh chạy, số đạt/lỗi/chưa chạy và lý do, liên kết CI, giới hạn, cách quay lui và bước tiếp. Không đưa khóa, tài khoản, tên tệp cá nhân hoặc ảnh từ kho thật lên GitHub.
4. Đọc kết quả từng bước CI trên đúng commit. Nếu thiếu môi trường, ghi rõ phần nào chưa chạy và hoàn thành các phần độc lập còn làm được. Chỉ G00 sửa tài liệu tổng, danh mục chung và workflow chung. Kết thúc bằng link PR, phần còn chờ và hướng dẫn kiểm tra sau khi tích hợp.

Ghi mốc bàn giao riêng ở `docs/workstreams/parallel-20261215/ket-qua/G08.md` nếu cần lưu bằng chứng lâu dài. Không sửa tệp của luồng khác.

## Mã tham khảo để đối chiếu

Chỉ xử lý những phần liên quan đến mục tiêu và phạm vi đã giao. Các mã dưới đây giúp tra cứu và ghi nhận việc còn lại.

- Mã chức năng trong danh mục #102 gồm LINK-04, CAP-06, ORG-01, ORG-02, ORG-08, GATE-07.

- Mã đối chiếu trong kế hoạch gồm KT-103, KT-107, KT-110, KT-119, KT-129, U06, U22, U23, N06, N09, N10, N11, N12, N17.

Các PR có thể dùng để đối chiếu gồm #72, #55.

---

# G09 · Kiểm tra tiếp nhận nhiều nguồn và trích nội dung

[Kế hoạch và 10 đề bài](README.md) · [Kiểm tra trên Windows](Kiem-tra-Windows.md) · [193 chức năng](193-chuc-nang.csv) · [90 mục kiểm tra](90-muc-nghiem-thu.csv) · [PR đang làm cho G09](https://github.com/cavoixanh638/kho-tri-thuc/pulls?q=is%3Apr+is%3Aopen+head%3Atask%2Fg09-source-intake)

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
