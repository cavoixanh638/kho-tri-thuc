# Tìm đúng phần trong một tài liệu

Kiểm tra ngày 21/12/2026 trên [mã de67aaf](https://github.com/cavoixanh638/kho-tri-thuc/commit/de67aafc2d6ab4d8c7bea43eec3879337a5fda03), từ [main sau PR #117](https://github.com/cavoixanh638/kho-tri-thuc/commit/a8b87570eb94f1ab03ab5489ed61c0ffd7f09180). Dùng Windows, Python 3.13.15 và PostgreSQL 18.4 riêng. Ứng dụng đang dùng trên máy và dữ liệu cá nhân được giữ nguyên.

## Người dùng thấy gì?

1. Gõ như trước để tìm theo từ. Có thể mở kết quả ngay.
2. Nếu chỉ nhớ ý, bấm **Tìm nguồn khác**. Khi một phần của tài liệu khớp nhất, ứng dụng dùng phần đó để xếp lại kết quả. Mỗi ghi chú xuất hiện tối đa một lần.
3. Xem đoạn trích và vị trí đi kèm, chẳng hạn trang 2 hoặc tên đề mục. Bấm tên ghi chú để kiểm tra nguồn. Dòng vị trí giúp tìm lại trong tài liệu. Nút mở ghi chú chưa tự chuyển đến mọi trang hay mốc phát.

## Đã kiểm tra những gì?

| Phép thử | Kết quả | Phạm vi |
| --- | --- | --- |
| Tìm mặc định trên bộ công khai | 1.000/1.000 trang kết quả trùng bản đối chiếu, 0 thay đổi | So hàm băm toàn trang, gồm vị trí, điểm, đoạn trích và phân trang. So riêng danh sách 5 ID đầu. Chặn gọi hàm đọc đoạn ngữ nghĩa trong khi chạy. |
| Nhập 940 ghi chú có mô hình sẵn | 940 mục có việc chờ xử lý, mỗi mục một việc | Kiểm tra xếp hàng sau khi lưu. Chưa đo thời gian xử lý hết 940 mục trong nền. |
| P16, 73 câu có nguồn và 13 câu âm | 73/77 nguồn chuẩn trong 5 mục, đúng 73/76 nguồn trả về. Mốc 95% là 10,94 ms | 86 lượt gọi dịch vụ đã làm nóng. Không có lỗi đoạn trích, truy cập chéo tài khoản hay vi phạm điều kiện câu âm của P16. |
| Tiến trình nền và mô hình thật | Chuẩn bị xong 5/5 mục trong 6,47 giây, tính từ khi khởi động tiến trình | Có biên nhận trước khi nạp mô hình. Một ghi chú thường và bốn tệp thử nhỏ. Lượt tìm đầu đọc bốn nhóm đoạn từ đĩa. Ba lượt tiếp theo đọc lại từ RAM. Không tính lại véc-tơ nội dung ở bốn lượt này. |
| Đổi phiên bản tệp | Sau khi thay phụ đề bằng tệp trống, đoạn trích và mốc thời gian cũ đều biến mất | Kiểm tra bằng BGE-M3 và mô hình xếp hạng BGE chạy trên CPU. |
| Quy mô | [10.000 văn bản WebFAQ và 500 câu hỏi gốc](../deep-scale/README.md) | Đo riêng khâu lấy 5 véc-tơ gần nhất. Giữ quét trực tiếp bằng NumPy. |

Bốn tệp nhỏ dùng để kiểm tra cấu trúc và tọa độ. Tất cả được trích trên máy qua `extract_from_staging`. Tiến trình `run_worker --queue deep-search` chạy riêng rồi dừng trước khi gọi tìm sâu. Phí API của các phép thử là 0 đồng.

| Loại tệp thử | Cần tìm | Nguồn đứng đầu, vị trí trả về |
| --- | --- | --- |
| PDF ba trang bằng tiếng Anh | Câu hỏi tiếng Việt về nơi phát hiện cá voi xanh | Đúng tệp, trang 2 |
| Phụ đề SRT | Ga khởi hành của chuyến tàu | Đúng tệp, dòng phụ đề 2, từ 72,5 đến 78 giây |
| DOCX | Thời điểm hái cà phê | Đúng tệp, đề mục “Lịch thu hoạch”, khối 4 |
| Markdown | Nhạc cụ một dây | Đúng tệp, đề mục “Nhạc cụ” |

Bốn ví dụ này xác nhận luồng đọc tệp hoạt động. Còn thiếu một tập tệp dài có người chấm độc lập để đo mức cải thiện khi sử dụng hằng ngày. Bộ 1.000 câu công khai dùng 940 ghi chú văn bản, không có đề mục khớp quy tắc tách mới. Đợt này chạy lại **tìm mặc định** trên toàn bộ 1.000 câu. Số **920/940** của nút tìm sâu thuộc [lần đo trước](DOI_CHIEU_QLVB.md). Cả 60 câu bị rút nguồn vẫn có gợi ý trong lần đo đó. Đừng xem thứ hạng là bằng chứng cho kết luận có hoặc không.

## Cách kiểm tra lại

- Dùng cơ sở dữ liệu PostgreSQL thử riêng, thư mục mô hình cục bộ và bộ nhớ đệm mới theo [hướng dẫn vận hành](../../docs/operations/LOCAL_SETUP.md#nút-tìm-nguồn-khác). Từ `apps/backend`, chạy `python manage.py test search.test_index_jobs search.test_deep_parts processing.test_clips`. Các bài tự động dùng mô hình thay thế để kiểm soát thứ tự, lỗi ghi đĩa, giao dịch hủy, sửa khi đang tính, mất quyền, tệp cũ và bản xem trước web đến muộn.
- Với mô hình thật, tạm dừng riêng tiến trình lập chỉ mục của môi trường thử. Lưu một ghi chú và bốn tệp có nội dung khác nhau đã biết trước vị trí. Chờ trích xong. Đếm `Job` có loại `prepare_deep_index` và trạng thái `queued`. Chạy tiến trình nền rồi kiểm tra đủ năm việc `done`. Mở lại API bằng cùng thư mục đệm để tránh dùng RAM từ lượt trước.
- Nhập câu hỏi về chi tiết chỉ có ở từng tệp, bấm **Tìm nguồn khác**, kiểm tra nguồn đầu và vị trí. Để kiểm tra việc dùng lại véc-tơ, bọc lời gọi `SearchService.search(..., other_sources=True)` trong `search.deep_start_profile.capture()`. Các bộ đếm `passages_built` và `index_rebuilt_documents` phải bằng 0 hoặc vắng mặt. Xem thêm `passages-v1_disk_hit` và `passages-v1_memory_hit`.
- Dùng [quy trình đối chiếu G05](README.md) và [mã tạo bộ thử công khai](../vietnamese-journeys/public-1000/README.md) cho 1.000 câu. Giữ nguyên dữ liệu, định danh, mốc thời gian và bộ lọc. Đối chiếu `default_digest` trên từng câu với nhật ký gốc đã kiểm SHA-256 theo [kết quả G05](ket-qua-20261220.json).
- Kiểm tra máy chủ bằng `python manage.py test`, giao diện bằng `npm test` và `npm run build` trong `apps/web`. Khôi phục dữ liệu thử theo [quy trình sao lưu](../../docs/operations/BACKUP_RESTORE.md). Chưa thử Drive cá nhân, điện thoại thật, cập nhật bản Windows đang dùng hay tải đồng thời nhiều người.

## Khi nào nên đo lại?

Cần đo thêm thời gian từ lúc bấm đến lúc thấy đoạn trích trên kho có nhiều trang và phụ đề, khi vừa sửa tệp và khi bộ nhớ đệm trống. Lần thử tiếp theo nên ghi cả số câu tìm thêm và số câu từng đúng bị mất, tỷ lệ chọn đúng trang hoặc mốc thời gian, RAM và thời gian chờ. Khi kho có nhiều đoạn trên mỗi ghi chú, nên so lại HNSW sau khi áp dụng bộ lọc tài khoản và thư mục.
