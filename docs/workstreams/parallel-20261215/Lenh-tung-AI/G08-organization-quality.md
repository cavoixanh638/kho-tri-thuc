# G08 · Đo chất lượng tự xếp nhóm và gợi ý liên quan

[Kế hoạch và 10 đề bài](../README.md) · [Kiểm tra trên Windows](../Kiem-tra-Windows.md) · [193 chức năng](../193-chuc-nang.csv) · [90 mục kiểm tra](../90-muc-nghiem-thu.csv) · [PR đang làm cho G08](https://github.com/cavoixanh638/kho-tri-thuc/pulls?q=is%3Apr+is%3Aopen+head%3Atask%2Fg08-organization-quality)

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
