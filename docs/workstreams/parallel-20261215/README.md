# Kho Tri Thức · Kế hoạch làm song song trên GitHub

**Ngày 20/12/2026** · [Kết quả G04, G05, G06, G08 và G09](ket-qua/G04-G05-G06-G08-G09.md). Thư viện đã được đo lại trên 10.000 mục. Đã sửa lỗi đọc tệp và tách phụ đề. Giữ cấu hình tìm sâu cùng quy tắc phân nhóm hiện tại.

**Cập nhật ngày 15/12/2026.** G01, G02, G03 và G07 đã được ghép và kiểm thử chung. Xem [kết quả, giới hạn và việc còn lại trên Windows](ket-qua/G01-G02-G03-G07.md) trước khi giao việc tiếp. Các đề bài dưới đây lưu lại phạm vi ban đầu.

Kế hoạch lập ngày 13/12/2026, đối chiếu lại với [main tại 486114b](https://github.com/cavoixanh638/kho-tri-thuc/tree/486114b472fa03bcc13a69a8cacce259a1340caa) ngày 15/12/2026. Mở [danh sách PR hiện tại](https://github.com/cavoixanh638/kho-tri-thuc/pulls) trước khi nhận việc. Bảng ghi phân công dự kiến, chưa ghi nhận AI nào đã bắt đầu.

## Chọn một đề bài

| Mã | Ưu tiên | Đề bài gửi riêng cho AI | Nhánh dự kiến |
| --- | --- | --- | --- |
| [G01](Lenh-tung-AI/G01-upload-event.md) | P0 | [Ghi lịch sử khi tải tệp](Lenh-tung-AI/G01-upload-event.md) | `task/g01-upload-event` |
| [G02](Lenh-tung-AI/G02-file-receipt.md) | P0 | [Hiển thị biên nhận và lịch sử tệp](Lenh-tung-AI/G02-file-receipt.md) | `task/g02-file-receipt` |
| [G03](Lenh-tung-AI/G03-workspace-port.md) | P0 | [Đưa phần giao diện hữu ích của PR #102 sang main mới](Lenh-tung-AI/G03-workspace-port.md) | `task/g03-workspace-port` |
| [G00](Lenh-tung-AI/G00-catalog-integration.md) | P0 | [Đối chiếu kế hoạch và điều phối tích hợp](Lenh-tung-AI/G00-catalog-integration.md) | `task/g00-catalog-integration` |
| [G04](Lenh-tung-AI/G04-library-10k.md) | P1 | [Đo và tối ưu thư viện 10.000 mục](Lenh-tung-AI/G04-library-10k.md) | `task/g04-library-10k` |
| [G05](Lenh-tung-AI/G05-deep-search-start.md) | P1 | [Rút ngắn lượt Tìm nguồn khác đầu tiên](Lenh-tung-AI/G05-deep-search-start.md) | `task/g05-deep-search-start` |
| [G06](Lenh-tung-AI/G06-media-viewer.md) | P1 | [Kiểm tra trình xem PDF, âm thanh và video](Lenh-tung-AI/G06-media-viewer.md) | `task/g06-media-viewer` |
| [G07](Lenh-tung-AI/G07-drive-reconcile.md) | P1 | [Đối soát Drive khi mất mạng hoặc đổi quyền](Lenh-tung-AI/G07-drive-reconcile.md) | `task/g07-drive-reconcile` |
| [G08](Lenh-tung-AI/G08-organization-quality.md) | P1 | [Đo chất lượng tự xếp nhóm và gợi ý liên quan](Lenh-tung-AI/G08-organization-quality.md) | `task/g08-organization-quality` |
| [G09](Lenh-tung-AI/G09-source-intake.md) | P1 | [Kiểm tra tiếp nhận nhiều nguồn và trích nội dung](Lenh-tung-AI/G09-source-intake.md) | `task/g09-source-intake` |

P0 là bốn việc ưu tiên trước. Các việc P1 có thể tiến hành song song trên môi trường thử riêng. [Đọc cả 10 đề bài trong một tệp](Tat-ca-de-bai.md) nếu cần rà soát chung.

## Cách phối hợp

1. Mỗi AI chỉ xử lý mã được giao. Lấy mã nguồn từ nhánh main mới nhất và đọc [quy tắc của repo](https://github.com/cavoixanh638/kho-tri-thuc/blob/main/AGENTS.md). Nếu nhánh tài liệu này chưa được gộp, vẫn có thể đọc trực tiếp đề bài tại liên kết được gửi.
2. Kiểm tra nhánh và PR đang mở. Khi bắt đầu có thay đổi, mở một PR nháp từ nhánh riêng về main. Đặt mã G00–G09 ở đầu tiêu đề, ghi tiến độ, phiên bản đã thử, kết quả và việc cần phối hợp ngay trong PR. G00 theo dõi các đường dẫn và kiểm tra khi ghép thử.
3. Giữ nguyên cách tìm mặc định. Không dùng dữ liệu cá nhân, tài khoản Drive thật hoặc API trả phí. Không tự gộp, đóng PR hay triển khai. Chỉ người phụ trách máy Windows kiểm tra trên máy thật sau khi có phiên bản được duyệt.

Các mã G00–G09 trong bảng là ký hiệu phân công của đợt này. G01–G17 ở cột nguồn của danh mục chỉ các báo cáo nghiên cứu trước đó. Nhóm nghiệm thu G1–G5 được ghi ở phần cuối.

**Việc trên máy Windows** được tách riêng trong [biên bản kiểm tra và các bước cần làm sau tích hợp](Kiem-tra-Windows.md). Gói này chỉ chứa tài liệu công khai và kết quả tổng hợp.

## Tài liệu tra cứu

- [193 chức năng](193-chuc-nang.csv) có tên diễn giải bằng tiếng Việt, tên gốc, trạng thái nháp, đầu mối và tiêu chí. Cột đầu mối không cấp quyền làm mọi chức năng của nhóm ngay.
- [94 đề xuất gốc](94-de-xuat.csv) kèm PR nguồn và các mã liên quan.
- [68 PR mở khi kiểm kê](68-PR-dang-mo.csv) ghi người rà soát và việc nên đối chiếu.
- [90 mục kiểm tra](90-muc-nghiem-thu.csv) gồm 45 mã KT, 23 điều kiện U, 17 tình huống N và 5 nhóm nghiệm thu. Các bảng có phần giao nhau, không cộng số dòng thành tổng số việc phải làm.
- [Bằng chứng Windows đã lược thông tin riêng](Kiem-tra-Windows.md) để AI đối chiếu, không kèm dữ liệu gốc.

## Thứ tự ghép để thử

1. G01 và G02 cùng dùng hợp đồng trong đề bài. Ghép vào nhánh thử, kiểm biên nhận, lịch sử, bộ lọc, thử lại và khôi phục. G01 viết phía máy chủ, G02 viết giao diện.
2. G03 chuyển phần giao diện từ #102. Không sửa CaptureScreen.tsx. G02 phát sự kiện cập nhật cây sau khi có biên nhận, G03 nhận sự kiện. G00 chịu trách nhiệm tài liệu chung và workflow, không chép đè mã của G02 hoặc G03.
3. G04–G09 tự kiểm trên cùng mốc đối chứng. G04 đo thư viện và chỉ đọc SearchService, G05 tối ưu tìm sâu. G06 phụ trách trình xem, G07 phụ trách lớp lưu trữ. Thử chung G06 và G07 để phát hiện hồi quy. G08 giữ phần phân nhóm, G09 giữ phần trích nguồn.
4. Đầu mối G00 kiểm tra cả bản đã ghép, quyền truy cập, dữ liệu và từng bước CI. Có thể đề xuất gộp riêng bản sửa lịch sử đạt yêu cầu mà không chờ toàn bộ phần giao diện. Người dùng quyết định việc gộp và triển khai. Đề bài đợt sau chỉ là danh sách chờ, không mở thêm cùng lúc khi chưa thống nhất phạm vi.

## Đợt sau và điều kiện mở

| Mã | Nội dung | Khi nào | Phạm vi | Điều kiện và việc cần làm |
| --- | --- | --- | --- | --- |
| B01 | Sửa và đọc ghi chú | Sau G03 | EDIT, WS, TREE, NAV · KT-115/122/123/124 | Hoàn thiện phần chưa có sau khi đối chiếu #102. Ưu tiên bảo toàn bản nháp, hoàn tác, tự lưu, gõ tiếng Việt, bảng Markdown, liên kết đoạn, phím tắt và thứ tự cha–con. Thử 40 mẫu Markdown qua lưu, tải lại và chuyển chế độ. Phiên bản nội dung và đổi trình soạn cần thiết kế, thử chuyển đổi và quay lui riêng. |
| B02 | Từ kết quả đến đúng nguồn | Sau G03, G06, G09 | CLIP, SOURCE, SEARCH-07 · KT-116/126 | Mở đúng trang, đoạn web hoặc mốc phát, chỉ dẫn khi nguồn cũ đã thay đổi. Sau đó mới làm bôi chọn, trích dẫn cạnh ghi chú, tổng hợp trích dẫn và chế độ đọc song song. Kiểm 30 trích dẫn và 10 lần thêm vào bài cũ. |
| B03 | Quản lý tệp và xuất từng bài | Sau G01 và G03 | PORT, KT-008/009/127 | Ưu tiên tải Markdown cục bộ một bài, in hoặc xuất bản đọc PDF, rồi gói có tệp đính kèm kèm mã băm. Thử Vault 100 ghi chú, 200 liên kết, nhập lặp, xung đột và khôi phục sự kiện tệp. Chưa bật đồng bộ nhiều máy. |
| B04 | Loại bài, thuộc tính và kiểu xem | Sau G03 và G04, thống nhất dữ liệu trước | TYPE, VIEW · KT-118/121/125 | Chốt loại bài và trường dữ liệu, mẫu nhập, quan hệ, lọc và sắp xếp. Sau khi có hợp đồng mới làm sửa ô, cột, lịch và bảng theo trạng thái. Dùng cùng UUID, kiểm số đếm, bộ lọc đã lưu và vòng sao lưu. Không đổi lược đồ hàng loạt cùng đợt. |
| B05 | Quản lý đề xuất và hộp thư đến | Sau G02, G03 và G08 | LINK, ORG, CAP · KT-103/110/119/129 | Giữ bền vững quyết định bỏ hoặc giữ gợi ý và cho hoàn tác. Sau đó làm hàng đợi duyệt, xử lý hàng loạt, đánh dấu đã xử lý và lưu trữ. Gợi ý cùng nhóm, quan hệ do người dùng tạo và quan hệ do máy đề xuất phải phân biệt được. |
| B06 | Đánh giá câu thiếu nguồn | Sau G05, chỉ thử nghiệm riêng | SEARCH-05/06/08, GATE-07 · KT-104/107 | Giữ cách tìm hiện tại. Đo cách cảnh báo ít bằng chứng khi đã rút nguồn, so số gợi ý sai trên 60 câu và số câu mất đúng trên 940 câu. Phân biệt câu có đáp án “không”. Không tự ẩn kết quả hay đổi mặc định. Dùng bộ công khai mới có nguồn để kiểm tra chéo trước khi đề xuất. |
| B07 | Kiểm thử tích hợp và phục hồi | Khi có nhánh tích hợp và phiên bản ứng viên | GATE, U01–U23 theo điều kiện · KT-114/128 | Đối chiếu phiên bản, chạy kiểm thử giao diện, máy chủ, sao lưu và khôi phục, quyền người dùng, mạng gián đoạn, thử lại và năng lực 100 → 1.000 → 10.000 trên môi trường cách ly. Đo trang đầu và các trang sau. Tách tệp thật khỏi dữ liệu mô phỏng. Tạo phương án quay lui trước khi xin người dùng duyệt. |
| B08 | Tính năng chỉ làm khi có nhu cầu và quyền | Chưa giao triển khai | AI, MEET, VIS, Android, PORT có điều kiện · KT-105/120/130/201–204 | Đánh giá từng nhu cầu về trợ lý đọc nguồn, mẫu họp, bản đồ trực quan, Android, nhận dạng ảnh, bản xuất ChatGPT và kết nối bổ sung. Lưu các hạng mục đã có mã thử. Không tự mở dịch vụ, thanh toán, chia sẻ kho hoặc thay đổi hạ tầng. Muốn làm mục nào phải xác định phạm vi, dữ liệu, điều kiện thử và cách tắt mục đó. |

## Năm nhóm nghiệm thu

| Mã | Nhóm | Còn cần chứng minh |
| --- | --- | --- |
| G1 | Sự toàn vẹn của dữ liệu | G01 và G02 đã bổ sung lịch sử gửi tệp mới ở [#114](ket-qua/G01-G02-G03-G07.md). Cần xác nhận lại bằng tệp mới sau khi nâng bản Windows. |
| G2 | Trải nghiệm trên trình duyệt | Có bằng chứng 13/13 hành trình và 104/104 thao tác bàn phím trên main. Sau tích hợp kiểm lại các luồng mới, thiết bị và công nghệ hỗ trợ. |
| G3 | Chất lượng tìm và tự xếp nhóm | Cả hai cấu hình tìm sâu giữ 920/940 câu có nguồn. Cả 60 câu đã rút nguồn vẫn nhận gợi ý. Chưa có đánh giá độc lập của người dùng về các nhóm và gợi ý. |
| G4 | Quy mô và thời gian chờ | Đã đo danh sách, tìm kiếm và khôi phục trên 10.000 mục thử. Chưa xác nhận trên kho video lớn. |
| G5 | Vận hành, sao lưu và quay lui | Bản Windows cục bộ đang hoạt động. Cần bản sao độc lập, kế hoạch khôi phục khi mất máy và nghiệm thu sau nâng cấp. HTTPS chỉ khi mở truy cập từ xa. |

## Căn cứ và điểm cần tránh

- [Main đã kiểm](https://github.com/cavoixanh638/kho-tri-thuc/tree/486114b472fa03bcc13a69a8cacce259a1340caa) · [Kế hoạch](https://github.com/cavoixanh638/kho-tri-thuc/blob/main/docs/MASTER_PLAN.md) · [Tiêu chí](https://github.com/cavoixanh638/kho-tri-thuc/blob/main/docs/ROADMAP_AND_TESTS.md) · [Hiện trạng](https://github.com/cavoixanh638/kho-tri-thuc/blob/main/docs/CURRENT_STATE.md) · [Kiểm thử main](https://github.com/cavoixanh638/kho-tri-thuc/actions/runs/49068463218).
- [PR #102](https://github.com/cavoixanh638/kho-tri-thuc/pull/102) là nháp. Bản b6ad876 chứa tất cả thay đổi của [#101](https://github.com/cavoixanh638/kho-tri-thuc/pull/101), thêm 20 commit. So với main đã kiểm, #102 có 33 commit riêng và thiếu 91 commit. [Kiểm thử #102](https://github.com/cavoixanh638/kho-tri-thuc/actions/runs/45740755246) đạt trên nhánh nền cũ. Tránh hợp nhất cả hai nhánh cũ hoặc chép đè phần tìm kiếm trên main.
- [Danh mục cuối trên nhánh #102](https://github.com/cavoixanh638/kho-tri-thuc/blob/b6ad876af5661c7163a2cb3d5944a69c406dcb28/docs/FEATURE_CATALOG_AND_PLAN.md) gồm **193 chức năng trong 17 nhóm**, truy về 94 đề xuất. Bản nháp ghi 37 mục có mã, 58 làm một phần, 68 còn thiếu, 30 hoãn có điều kiện. Đây là tình trạng ghi trên nhánh đó. Phải so với main và lần kiểm tra thật trước khi kết luận. Số 176 trên tiêu đề PR đã cũ.
- [Issue #90](https://github.com/cavoixanh638/kho-tri-thuc/issues/90) theo dõi hiệu năng. [Issue #96](https://github.com/cavoixanh638/kho-tri-thuc/issues/96) theo dõi PDF và MP4 thật. Có 68 PR mở khi kiểm kê, trước khi đăng kế hoạch này. Nhiều PR cũ đã có phần tương đương trong nhánh khác. G00 kiểm tra lại trạng thái tại lúc bắt đầu.
- Khi chặn mạng cho phép đo ngày 12/12, tìm sâu cho đúng nguồn trong năm gợi ý đầu ở 920/940 câu có nguồn, giữ 392 câu đã đúng theo mặc định. Cả 19 câu trả lời “Không” có nguồn đều tìm thấy. 60/60 câu bị rút nguồn vẫn nhận gợi ý. Giữ nguyên mặc định, tách riêng bài đo cảnh báo thiếu bằng chứng.
