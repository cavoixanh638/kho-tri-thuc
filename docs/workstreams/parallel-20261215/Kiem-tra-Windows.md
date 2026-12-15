# Dữ liệu tổng hợp đã kiểm trên Windows ngày 13/12/2026, bản 486114b

[Trở lại kế hoạch](README.md) · [G01 máy chủ](Lenh-tung-AI/G01-upload-event.md) · [G02 giao diện](Lenh-tung-AI/G02-file-receipt.md) · [G05 tìm sâu](Lenh-tung-AI/G05-deep-search-start.md)

## Đã kiểm tra trên phiên bản dùng để đối chiếu

- Gửi một PDF thử 45.192 byte qua giao diện thật. Biên nhận 92 ms. Từ khi máy chủ tiếp nhận đến khi xác minh Drive mất 3,966 giây. Đã mở được trang PDF, đọc lại từ Drive đúng từng byte và SHA-256. Có đúng một bản theo mã tệp. Thử lại bằng đường đọc từng phần cũng khớp.
- Lỗi đã tái hiện. Thư viện mở được tệp nhưng Lịch sử tiếp nhận lọc đúng ngày và Vừa tiếp nhận không hiển thị. Mục thử có một Asset, không có CaptureEvent. Khôi phục vẫn giữ nguyên tình trạng này. Chưa sửa bằng tay.
- Sao lưu v5 sau tải lên, khôi phục vào PostgreSQL 18 riêng khớp 18/18 nhóm. Đọc được tệp gốc lưu riêng. Kiểm tra đối chiếu chỉ đọc 3 lần PDF và 3 đoạn MP4 đều khớp. Không suy thành nghiệm thu phát/tua toàn bộ video hay kiểm thử tải lớn.
- Khi chặn kết nối ra ngoài cho tiến trình tìm trên bản khôi phục, PDF xếp đầu với từ khóa có dấu, không dấu và mã. Tìm sâu cho một câu khác xếp thứ hai. Hai tiến trình mới mất 15,142 và 14,013 giây ở lượt sâu đầu. Năm lần lặp lại cùng câu có trung vị 1,397 giây. Đây là số đo một mục thử qua SearchService, không phải số liệu toàn kho.
- Khi trích dẫn, ghi đây là kết quả Windows do người điều phối cung cấp, tách khỏi phần AI tự chạy. Không khẳng định đã nghiệm thu bản mã mới.

## Phần chỉ thực hiện trên máy người dùng

Các việc dưới đây do người phụ trách Windows thực hiện riêng. AI nhận việc qua GitHub có thể dùng dữ liệu mẫu để kiểm tra phần mã của mình.

| Khi nào | Việc cần thực hiện | Điều kiện xác nhận |
| --- | --- | --- |
| Trước khi cập nhật bản đã duyệt | Đối chiếu phiên bản, sao lưu cơ sở dữ liệu và giữ riêng bản gốc. Kiểm tra khả năng quay lại bản trước. | Mã băm trùng khớp và khôi phục được trên cơ sở dữ liệu trống. |
| Sau G01 và G02 | Gửi tệp có tên tiếng Việt qua giao diện, thử lại, lọc ngày và mở tệp từ lịch sử. | Một lần gửi thành công có đúng một sự kiện, không mất bản gốc, không nhân bản khi thử lại. Phân biệt đã nhận với đã xác minh trên Drive. |
| Sau G03 | Kiểm tra cây thư mục, thẻ, bản nháp, phím tắt, bộ gõ tiếng Việt, thu phóng và trình đọc màn hình. | Giữ nội dung và vị trí khi chuyển bài, đóng và mở lại. |
| Sau G05 | Đo lại lượt đầu và lượt lặp trên cùng máy, thử khi tiến trình không kết nối ra ngoài. | Báo thời gian, thứ hạng, câu được thêm và mất, đối chiếu tìm mặc định. |
| Sau G06 và G07 | Đọc lại tệp được phép qua Drive, thử đúng trang PDF và mốc phát video. | Kiểm tra tính toàn vẹn, thời gian chờ và trạng thái sau kết nối lại. Thử thay đổi quyền trong môi trường riêng. |
| Khi có dữ liệu được phép | Đánh giá tìm kiếm và phân nhóm với 30–50 mục được chấm độc lập. | Ghi rõ phạm vi, cách chấm và số lượt cần sửa. Không công bố dữ liệu cá nhân. |
| Khi có đích lưu độc lập được duyệt | Tạo thêm bản sao ngoài máy đang chạy và kiểm tra phục hồi. | Bản sao trên cùng ổ chưa đủ để phục hồi khi mất máy. Không tự gửi dữ liệu ra ngoài. |

Các số đo ngày 13/12 phản ánh phiên bản đã ghi ở đầu trang. Không dùng chúng để kết luận rằng mã mới đã được nghiệm thu. Không có tệp gốc, thông tin tài khoản hay bản sao cơ sở dữ liệu trong gói bàn giao.
