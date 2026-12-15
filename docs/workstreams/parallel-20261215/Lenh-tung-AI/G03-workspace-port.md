# G03 · Đưa phần giao diện hữu ích của PR #102 sang main mới

[Kế hoạch và 10 đề bài](../README.md) · [Kiểm tra trên Windows](../Kiem-tra-Windows.md) · [193 chức năng](../193-chuc-nang.csv) · [90 mục kiểm tra](../90-muc-nghiem-thu.csv) · [PR đang làm cho G03](https://github.com/cavoixanh638/kho-tri-thuc/pulls?q=is%3Apr+is%3Aopen+head%3Atask%2Fg03-workspace-port)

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
