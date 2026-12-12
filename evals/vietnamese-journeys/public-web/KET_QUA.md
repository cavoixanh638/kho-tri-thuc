# Tìm được tài liệu ở bao nhiêu câu?

Sau khi dùng **Tìm gần đúng** nếu có nút, Kho Tri Thức đưa đúng tài liệu vào năm mục đầu ở **429/568 câu (75,5%)**. Giữ ba mục đầu của app và cho người dùng mở thêm hai gợi ý từ QLVB nâng kết quả lên **507/568 (89,3%)**. Cách này cũng đưa ra gợi ý ở cả 36 câu đã chủ động bỏ tài liệu chứa đáp án.

Đây là phép đo ngày 28/11/2026 trên 604 câu tiếng Việt đã được công bố và 451 ghi chú. Trong bảng, một câu đạt khi danh sách có đúng đoạn mà nguồn gốc dùng làm căn cứ. Người dùng có thể đọc vài mục để tìm đoạn này. Thời gian và tỷ lệ người thật nhận ra câu trả lời cần được đo qua phiếu dùng thử. [Nguồn và cách chọn câu](README.md) · [Điểm từng nhóm](summary.json) · [Mã tài liệu theo thứ tự hiển thị ở từng câu](positions.jsonl)

| Cách tìm | Đúng nguồn ở mục đầu | Đúng nguồn trong tối đa năm mục | Có gợi ý dù đã bỏ nguồn (36 câu) |
| --- | ---: | ---: | ---: |
| Mặc định của app | 257/568 (45,2%) | 316/568 (55,6%) | 5/36 |
| App sau khi bấm **Tìm gần đúng** nếu có nút | 402/568 (70,8%) | 429/568 (75,5%) | 30/36 |
| Cũng bấm **Tìm gần đúng**, có bật bộ đọc Qwen | 402/568 (70,8%) | 429/568 (75,5%) | 30/36 |
| Chỉ dùng cách tìm của QLVB | 361/568 (63,6%) | 487/568 (85,7%) | 36/36 |
| Ba mục của app rồi xem thêm hai mục từ QLVB | 431/568 (75,9%) | 507/568 (89,3%) | 36/36 |

Nút **Tìm gần đúng** xuất hiện ở 469/604 câu. Ở 463 lượt, BGE thực sự xếp lại danh sách. Ở sáu lượt còn lại, app dùng thứ tự theo từ khóa. Với cách xem thêm, ba mục đầu tiên đã chứa đúng nguồn ở 428 câu. Hai mục bổ sung giúp tìm được nguồn ở 79 câu nữa. So với xem cả năm mục của app, cách xem thêm tìm được 78 nguồn mới và giữ lại cả 429 nguồn đã tìm được. Nếu app trả ít hơn ba mục, thẻ bổ sung xuất hiện ngay sau các mục đang có.

## Kết quả trong từng bộ

Mẫu số ở ba cột cuối là số câu có tài liệu đối chiếu trong kho. Bộ 36 câu có 12 câu trả lời **Có**, 12 câu trả lời **Không** và 12 câu đã bỏ tài liệu.

| Bộ | Có nguồn | Mặc định | Tìm gần đúng | Ba mục rồi xem thêm hai |
| --- | ---: | ---: | ---: | ---: |
| 120 câu | 114 | 58 | 81 | 97 |
| 400 câu | 384 | 218 | 296 | 348 |
| 48 câu | 46 | 24 | 34 | 41 |
| 36 câu đối chiếu | 24 | 16 | 18 | 21 |

| Nguồn câu hỏi | Có nguồn | Mặc định | Tìm gần đúng | Ba mục rồi xem thêm hai |
| --- | ---: | ---: | ---: | ---: |
| Quy định đại học (ViRHE4QA) | 300 | 162 | 178 | 244 |
| Bài nhận xét (ViRe4MRC) | 96 | 29 | 90 | 94 |
| Kiến thức phổ thông (XQuAD tiếng Việt) | 165 | 122 | 156 | 163 |
| Trang hỏi đáp của các đơn vị | 7 | 3 | 5 | 6 |

## Đọc các câu trượt

**Tìm gần đúng còn trượt vì thiếu tài liệu trong danh sách ứng viên.** Trong 139 câu có nguồn nhưng app chưa đưa vào năm mục đầu, 25 câu có nguồn ở vị trí 6–25, ba câu ở vị trí 26–75. Ở 111 câu còn lại, app đã hết trang mà vẫn thiếu đúng tài liệu. Riêng trong 78 câu mà cách bổ sung từ QLVB cải thiện, có 67 câu thuộc nhóm cuối này. Xếp lại danh sách cũ không thể đưa những tài liệu ấy lên đầu.

**Sự khác biệt tập trung ở câu hỏi quy định.** Nhóm này đóng góp 66 trong 78 câu cải thiện. Nhiều điều khoản dùng cùng thuật ngữ và khác nhau ở đối tượng áp dụng hoặc một điều kiện. Chẳng hạn, một thẻ nói cần xuất trình giấy tờ hợp lệ khi dự thi vẫn thiếu tên trường phải cấp thẻ sinh viên. Với câu về việc quên làm thủ tục trực tuyến của Vietnam Airlines, ba thẻ đầu nói về quy định đại học. Thẻ thứ tư mới dẫn người đọc đến cách làm thủ tục ở sân bay. [Câu hỏi của Vietnam Airlines](https://www.vietnamairlines.com/vn/vi/travel-information/check-in/online-check-in)

**Tìm thêm có giá phải trả khi kho thiếu tài liệu.** Với 36 câu đã bỏ nguồn, cách mặc định đưa ra kết quả ở năm câu, cách gần đúng ở 30 câu. Sau khi mở thêm, cả 36 đều nhìn thấy ứng viên. Ví dụ, với câu phân biệt bưu phẩm và bưu kiện, cả năm thẻ đều lạc đề. Riêng trong nhóm thiếu nguồn, sáu câu có danh sách ban đầu rỗng cũng nhận được gợi ý khi bấm thêm. [Câu 8 của Bưu điện Đồng Nai](https://dongnai.vnpost.vn/vn/cau-hoi-thuong-gap)

## Nếu chỉ cần đủ thông tin để tự kiểm tra

Mình đã soát cả 61 câu mà cách ba cộng hai trượt mã tài liệu gốc. Với **222 thẻ** thực sự hiện cho 61 câu này, có **9 câu** mà một thẻ khác đủ để trả lời. Ví dụ, câu hỏi về trình độ tiếng Nhật tối thiểu để xét tốt nghiệp chương trình chất lượng cao được dẫn đến một điều khoản khác vẫn ghi rõ **JLPT N3**. Với câu hỏi về quy định thu hồi bằng đại học, thẻ thứ tư nêu cụ thể trường hợp phải thu hồi và ai có thẩm quyền.

Nếu chấp nhận một đoạn khác có đủ thông tin, **516/568 câu (90,8%)** có căn cứ trong tối đa năm tài liệu. Trong 52 câu còn lại, 45 câu thiếu điều kiện quan trọng, ba câu chỉ hiện tài liệu sai chủ đề và bốn câu chỉ có thể suy ra gián tiếp. Chẳng hạn, quy định về người ký quyết định mở ngành chưa đủ để chứng minh việc mở ngành theo chủ trương của những đơn vị nào. Đây là lượt đọc và chấm của các mô hình sau khi chạy tìm kiếm. Tỷ lệ người dùng tự tìm được đáp án và thời gian họ bỏ ra vẫn cần đo riêng. [Phán định cho cả 61 câu](alternate-evidence.json)

## Câu trả lời “Không” và bằng chứng thực sự hiển thị

Ở **29 câu có căn cứ trả lời Không**, tìm mặc định đưa đúng tài liệu vào tối đa năm mục ở **20 câu**, Tìm gần đúng ở **22 câu**, còn cách ba cộng hai ở **28 câu**. Riêng với QLVB, kết quả là **29/29**. Những con số này đếm việc tìm được tài liệu.

Bật bộ đọc Qwen rồi chạy lại đủ 604 câu, gồm 469 lượt bấm thật, cho kết quả tìm nguồn y hệt theo từng câu. Bộ đọc thực sự được gọi ở 24 lượt, gồm 18 câu có đáp án Không và 6 câu có đáp án Có. Ở 36 câu đã bỏ tài liệu, bộ đọc không được gọi lần nào. Trong nhóm Không, 12/29 câu hiện đúng nhãn và đúng nguồn ở mục đầu. Trong nhóm Có, con số này là 2/19.

Ví dụ, với câu về tài khoản MoMo đã hủy, app chọn đúng ghi chú và trả lời **Không**, nhưng phần trích chỉ là tiêu đề ghi chú. Người đọc vẫn phải mở đoạn bên dưới mới biết MoMo coi việc hủy là vĩnh viễn. Ở câu về việc mượn thẻ của người khác vào thư viện, phần trích lại nói rõ bạn đọc phải dùng thẻ của chính mình. [Câu hỏi của MoMo](https://www.momo.vn/hoi-dap/tai-khoan-momo-da-huy-co-khoi-phuc-duoc-khong)

Khi chỉ đọc câu hỏi và phần trích ở kết quả đầu, **2/29 câu Không** và **1/19 câu Có** vừa đúng nhãn vừa đủ căn cứ. Ở một câu khác, phần trích nói giấy xác nhận được cấp trong vòng ba tháng. Giấy cấp cách đây hai tháng đáp ứng điều kiện, nhưng bộ đọc lại gắn nhãn **Không**. Chi tiết này chỉ ra hai lỗi khác nhau cần kiểm tra ở một câu trả lời tự động. Đoạn trích có nêu đúng điều kiện hay không, và nhãn có diễn đạt đúng điều kiện đó hay không. [Đối chiếu đủ 24 lượt đã gọi bộ đọc](reader-quality.json)

## Thời gian và cách sử dụng

Trên máy Windows dùng cho phép đo, thời gian trả trang đầu của app có trung vị **0,89 giây** và 95% số lượt hoàn tất trong **1,41 giây**. Một lượt bấm **Tìm gần đúng** có trung vị **3,11 giây**, mốc 95% là **4,63 giây**. Sau khi đã lập chỉ mục, phần tìm thêm của QLVB mất trung vị **70 ms**, mốc 95% là **105 ms**. Con số này gồm tính véc-tơ truy vấn và tìm trong PostgreSQL. Lượt lập chỉ mục tách riêng mất 350 giây cho 1.099 đoạn và tiêu đề đầu vào khác nhau. Hai phép đo có thời gian chạy đồng thời trên cùng máy. [Phiên bản thuật toán QLVB dùng trong phép thử](https://github.com/cavoixanh638/QLVB_System_new/blob/865bc2b66a81bb6324dcb70f9b92e9805f026cf0/packages/search/core.py)

Với Qwen bật, tính trên đủ 469 lượt bấm, trung vị là **3,05 giây**, mốc 95% là **10,89 giây**. Riêng 24 lượt thực sự gọi bộ đọc cần **21,66 giây** ở trung vị và **25,54 giây** ở mốc 95%. Phí gọi API bên ngoài là **0 USD** vì mô hình chạy cục bộ. Đồng hồ năng lượng của gói xử lý ghi **3,237 Wh** cho tổng 24 lượt đó, tương đương **0,135 Wh/lượt**. Chi phí điện của toàn máy chưa được đo.

Giữ cách tìm mặc định. Khi người dùng muốn xem rộng hơn, có thể trình bày ba tài liệu trước, kèm lựa chọn **Xem thêm hai tài liệu** và **Chưa đủ thông tin**. Với câu thiếu bối cảnh, nên thử hỏi một chi tiết có thể loại bớt tài liệu. Ví dụ, câu “Tôi có thể gửi túi xách, đồ dùng cá nhân ở đâu?” của Thư viện Đại học Đông Á trượt cả năm mục. Hỏi **“Bạn đang hỏi thư viện nào?”** sẽ cho biết phạm vi người dùng muốn tra. Với quy định đào tạo, chi tiết tương tự là chương trình đang theo học. Trong 227 ghi chú quy định, có chín đoạn cùng mang tên “Điều 1. Phạm vi điều chỉnh và đối tượng áp dụng”. [Câu hỏi gốc của Thư viện Đại học Đông Á](https://thuvien.donga.edu.vn/thu-vien/hoi-dap)

Tác dụng của câu hỏi làm rõ và thời gian người dùng cần để đọc tài liệu chưa được đo. Có thể dùng phiếu thử với người dùng để ghi cả việc tìm đúng, việc biết dừng và thời gian đọc thực tế.
