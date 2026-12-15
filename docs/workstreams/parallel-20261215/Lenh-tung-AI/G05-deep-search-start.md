# G05 · Rút ngắn lượt Tìm nguồn khác đầu tiên

[Kế hoạch và 10 đề bài](../README.md) · [Kiểm tra trên Windows](../Kiem-tra-Windows.md) · [193 chức năng](../193-chuc-nang.csv) · [90 mục kiểm tra](../90-muc-nghiem-thu.csv) · [PR đang làm cho G05](https://github.com/cavoixanh638/kho-tri-thuc/pulls?q=is%3Apr+is%3Aopen+head%3Atask%2Fg05-deep-search-start)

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
