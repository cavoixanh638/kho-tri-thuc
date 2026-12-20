# Tìm tài liệu trên 1.000 câu hỏi mới

> **Kết quả lịch sử ngày 29/11.** Bảng này so các cách tìm có ở thời điểm đó. Xem [đối chiếu với nút Tìm nguồn khác sau PR #116](../../deep-start/DOI_CHIEU_QLVB.md) trên cùng 1.000 câu.

Lượt đo ngày 29/11/2026 dùng 1.000 câu có nguồn công khai. Có 940 câu mà đoạn chứa đáp án nằm trong kho và 60 câu đã chủ động rút đoạn đó ra. Mỗi cách tìm nhận cùng câu hỏi, cùng 940 ghi chú. Một câu đạt khi người dùng có thể mở đúng ghi chú gốc từ danh sách đang xem. [Nguồn, cách chọn và cách dựng lại](README.md)

**QLVB tìm được đúng nguồn ở nhiều câu nhất khi cho xem năm mục, đạt 896/940 (95,3%).** Nếu người dùng chỉ đọc mục đầu sau khi đã chọn xem thêm, cách kết hợp ba mục của app với hai gợi ý QLVB đưa đúng nguồn lên đầu ở 780 câu. Cả hai cách dùng QLVB đều hiện ứng viên ở toàn bộ 60 câu đã rút tài liệu.

| Cách tìm | Đúng ngay mục đầu | Đúng trong tối đa 5 mục | Vẫn gợi ý khi đã rút nguồn |
| --- | ---: | ---: | ---: |
| Mặc định của app | 378/940 | 392/940 (41,7%) | 9/60 |
| Bấm **Tìm gần đúng** khi có nút | 701/940 | 714/940 (76,0%) | 50/60 |
| Chỉ dùng QLVB | 763/940 | **896/940 (95,3%)** | 60/60 |
| Ba mục của app, xem thêm tối đa hai mục | **780/940** | 866/940 (92,1%) | 60/60 |

Quy trình xem thêm lấy tối đa ba mục đầu sau lượt tìm của app rồi bổ sung tối đa hai mục khác từ QLVB. Khi danh sách ban đầu rỗng, mục đầu từ QLVB có thể lên vị trí thứ nhất. Ba mục ban đầu đã chứa đúng nguồn ở 713 câu. Hai mục bổ sung giúp tìm được nguồn ở 153 câu nữa. So với xem cả năm mục từ app, cách kết hợp tìm thêm được 153 câu và mất một câu. So với xem năm mục của riêng QLVB, cách kết hợp tìm thêm năm câu nhưng mất 35 câu. [Số liệu và so sánh theo từng cặp](summary.json) · [Thứ hạng ở từng câu](positions.jsonl)

| Nhóm nguồn | Có tài liệu trong kho | Mặc định | Tìm gần đúng | QLVB | Ba mục rồi xem thêm hai |
| --- | ---: | ---: | ---: | ---: | ---: |
| Các trang hỏi đáp WebFAQ | 540 | 218 | 374 | 503 | 477 |
| MLQA | 240 | 123 | 211 | 240 | 240 |
| Belebele | 130 | 34 | 112 | 129 | 126 |
| Đề án 06 Đồng Nai | 30 | 17 | 17 | 24 | 23 |

Các ô trong bảng đếm số câu có nguồn trong năm mục đầu. Riêng với 19 câu có đáp án **Không**, bốn cách lần lượt đạt **8, 13, 17 và 15 câu**. Với 35 câu có đáp án **Có**, các số tương ứng là **16, 24, 34 và 31**. Điểm ở đây tính theo việc tìm được tài liệu. Một lời đáp như “Có” có thể đi kèm hạn hủy phòng hoặc điều kiện áp dụng phí. Các điều kiện ấy có trong phần đáp án đầy đủ trên phiếu đối chiếu.

## Bấm Tìm gần đúng thay đổi điều gì?

Trong 940 câu có nguồn, app tìm mặc định đưa đúng ghi chú vào năm mục đầu ở 392 câu. Khi bấm **Tìm gần đúng** ở những câu có nút, người dùng thấy thêm đúng nguồn ở 322 câu, và vẫn thấy đủ 392 nguồn ban đầu. Nút xuất hiện 714 lần trên cả 1.000 câu. BGE thực sự xếp lại danh sách trong 652 lượt. Ở 62 lượt còn lại, trang trả tối đa một ứng viên.

Ví dụ, với câu hỏi cần có bao nhiêu sản phẩm để bắt đầu bán hàng trên website, lượt mặc định trả danh sách trống. Khi bấm **Tìm gần đúng**, kết quả đầu dẫn tới đoạn giải thích rằng cửa hàng có thể bắt đầu với số lượng phù hợp, không có mức tối thiểu cố định. [Câu hỏi trên trang của MDIGI](https://mdigi.vn/thiet-ke-website-ban-dong-ho/)

Ngược lại, ở câu hỏi Shakira thử giọng với Ciro Vargas tại đâu, đoạn ghi địa điểm đã được giữ ngoài kho. App mặc định trả danh sách trống. Sau khi bấm gần đúng, người dùng thấy năm mục. Mục đầu nói về sự hình thành Cao Câu Ly. Trên toàn nhóm 60 câu rút nguồn, lượt mặc định vẫn đưa ra gợi ý ở 9 câu, lượt gần đúng ở 50 câu. [Nguồn câu hỏi MLQA](https://github.com/facebookresearch/MLQA)

## Khi nào người đọc còn phải mở ghi chú?

MLQA đánh dấu rõ từ hoặc cụm từ dùng làm đáp án. Với 240 câu MLQA có tài liệu trong kho, tìm mặc định đưa đúng ghi chú vào năm mục đầu ở 123 câu. Chỉ 30 trong số đó hiện cả cụm đáp án trong phần trích trên chính thẻ kết quả. Sau khi dùng **Tìm gần đúng**, các con số lần lượt là **211 và 54**. Như vậy có 157 câu mà app đã tìm đúng ghi chú nhưng phần trích chưa hiện nguyên cụm đáp án. Phép đếm này chỉ kiểm tra chữ hiển thị. Để biết người dùng có nhận ra câu trả lời hoặc cần bao lâu để mở và đọc ghi chú, cần đo với người dùng thật.

## Thời gian chờ và chi phí

| Phần được đo | Số lượt | Trung vị | Mốc 95% |
| --- | ---: | ---: | ---: |
| Trả trang đầu của app | 1.000 | 0,94 giây | 1,55 giây |
| Một lần bấm Tìm gần đúng | 714 | 2,98 giây | 4,23 giây |
| Tổng thời gian hai lượt của app, chỉ bấm khi có nút | 1.000 | 2,93 giây | 5,26 giây |
| QLVB tính véc-tơ truy vấn và tìm trong PostgreSQL, sau lập chỉ mục | 1.000 | 75 ms | 115 ms |

App được gọi qua phiên đăng nhập thử trên Windows, mỗi trang tối đa 25 kết quả. Phép đo QLVB tính thời gian suy luận và truy vấn sau khi nạp mô hình. Chuẩn bị véc-tơ cho 2.008 đầu vào từ 940 ghi chú mất thêm 404 giây, một lần cho cả kho. Nếu cộng thời gian app với bước QLVB theo từng câu, cách xem thêm có trung vị 3,01 giây. Đây là ước tính từ hai lượt chạy riêng. Các số thời gian chưa bao gồm trình duyệt hay thời gian người dùng đọc. Phí gọi API bên ngoài cho các lượt tìm là **0 USD/lượt**. Điện năng và chi phí phần cứng chưa được đo. [Bản QLVB dùng để thử](https://github.com/cavoixanh638/QLVB_System_new/blob/865bc2b66a81bb6324dcb70f9b92e9805f026cf0/packages/search/core.py) · [BGE dùng để xếp lại kết quả của app](https://huggingface.co/onnx-community/bge-reranker-v2-m3-ONNX/tree/6f5ff65298512715a1e669753bc754d2bc8f367b)

## Đọc các tỷ lệ

Nhóm 60 câu rút nguồn chỉ lấy từ MLQA và dùng những đáp án có ít nhất hai từ đủ để đối chiếu. Một gợi ý xuất hiện khi thiếu nguồn không đồng nghĩa rằng app đã khẳng định một đáp án. Tương tự, tìm thấy đúng tài liệu chưa cho biết người dùng mất bao lâu để đọc hoặc tự trả lời. Toàn bộ câu của đề này khác với 604 câu đã đo trước đó. Hai lần chạy dùng hai kho ghi chú khác kích thước nên cần so sánh các phương án ngay trong từng bộ. [Kết quả bộ 604 câu](../public-web/KET_QUA.md)
