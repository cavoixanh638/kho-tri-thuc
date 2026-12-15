# G04 · Đo và tối ưu thư viện 10.000 mục

[Kế hoạch và 10 đề bài](../README.md) · [Kiểm tra trên Windows](../Kiem-tra-Windows.md) · [193 chức năng](../193-chuc-nang.csv) · [90 mục kiểm tra](../90-muc-nghiem-thu.csv) · [PR đang làm cho G04](https://github.com/cavoixanh638/kho-tri-thuc/pulls?q=is%3Apr+is%3Aopen+head%3Atask%2Fg04-library-10k)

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
