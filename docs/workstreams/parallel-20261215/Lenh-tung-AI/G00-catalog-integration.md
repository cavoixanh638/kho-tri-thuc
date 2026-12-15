# G00 · Đối chiếu kế hoạch và điều phối tích hợp

[Kế hoạch và 10 đề bài](../README.md) · [Kiểm tra trên Windows](../Kiem-tra-Windows.md) · [193 chức năng](../193-chuc-nang.csv) · [90 mục kiểm tra](../90-muc-nghiem-thu.csv) · [PR đang làm cho G00](https://github.com/cavoixanh638/kho-tri-thuc/pulls?q=is%3Apr+is%3Aopen+head%3Atask%2Fg00-catalog-integration)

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
