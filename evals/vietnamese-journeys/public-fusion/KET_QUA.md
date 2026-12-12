# Ghép hai bộ tìm kiếm có giúp tìm đúng và biết dừng?

**So với nút Tìm gần đúng hiện tại, cách ghép mới đưa đúng ghi chú vào năm mục đầu ở thêm 107 câu và giảm 45 lần gợi ý khi kho thiếu nguồn.** Phương án này giữ lượt tìm đầu của app, cho bấm tìm tiếp cả khi trang trống, rồi dùng QLVB và app lấy ứng viên. BGE đọc câu hỏi cùng từng ghi chú để xếp lại. Nếu điểm thấp, người dùng thấy “Chưa đủ căn cứ” và có thể chủ động chọn **Xem tài liệu liên quan**.

Lượt chạy ngày 30/11/2026 dùng 604 câu để chọn quy tắc, sau đó kiểm trên 1.000 câu khác. Cùng một cấu hình đã khóa được dùng cho hai bộ. Các số dưới đây đã được tính lại độc lập ngày 01/12/2026. Đây là phép mô phỏng trên kết quả truy vấn và điểm BGE chạy thật tại máy. App đang dùng quy trình cũ. [Nguồn dữ liệu và cách chấm lại](README.md)

Lượt thử tiếp theo xét một đoạn nguyên văn khi bộ lọc báo chưa đủ căn cứ. Trên cùng bộ 1.000 câu, số câu đúng trước khi mở danh sách liên quan tăng thêm 18. [Kết quả thử đoạn gợi ý](DOAN_GOI_Y.md)

## Người dùng thấy gì trên bộ 1.000 câu?

Với 940 câu có tài liệu trong kho, ba cột đầu đếm số câu người dùng thấy đúng ghi chú gốc. Với 60 câu đã rút tài liệu, cột cuối đếm số câu hệ thống để trống danh sách. Số lớn hơn tốt hơn ở cả bốn cột. Khi có nút, phép thử giả định người dùng bấm.

| Cách dùng | Đúng mục đầu / 940 | Trong ba mục / 940 | Trong năm mục / 940 | Để trống khi thiếu nguồn / 60 |
| --- | ---: | ---: | ---: | ---: |
| Tìm mặc định của app | 378 | 389 | 392 | 51 |
| Bấm Tìm gần đúng của app hiện tại | 701 | 713 | 714 | 10 |
| Dùng BGE và lọc theo độ tin cậy, ở những nơi đã có nút | 724 | 743 | 743 | 55 |
| **Cho bấm cả ở trang trống, dùng cùng bộ lọc** | **802** | **821** | **821** | **55** |
| Bấm thêm Xem tài liệu liên quan mỗi lần hệ thống báo chưa đủ căn cứ | 849 | 889 | 892 | 0 |

Kết quả đúng trong năm mục tăng từ **76,0% lên 87,3%** ở lượt tìm gần đúng có lọc. Nếu mở cả danh sách có điểm thấp, người dùng tìm được thêm **71** ghi chú gốc và đạt **94,9%**. Lựa chọn xem thêm xuất hiện 146 lần. Trong số đó, 71 lần có nguồn đúng trong năm mục, 20 lần kho có nguồn nhưng danh sách chưa tìm đúng, và 55 lần nguồn đã được rút. [Số liệu theo lượt bấm](button-1000.json)

Trong **19 câu có đáp án “Không”**, app hiện tại tìm đúng ghi chú ở 13 câu. Cách ghép có lọc tìm đúng 14 câu và tăng lên 18 khi người dùng mở cả danh sách liên quan. Với **35 câu có đáp án “Có”**, kết quả lần lượt là 24, 30 và 34. Đây là số lần tìm được ghi chú chứa căn cứ. Phép thử chưa đo người dùng đọc và trả lời đúng bao nhiêu câu.

Trên bộ 604 dùng để chọn tham số, có 568 câu còn nguồn và 36 câu đã rút nguồn. Theo cùng quy trình, app hiện tại tìm đúng trong năm mục ở **429/568** câu và để trống ở **6/36** câu thiếu nguồn. Cách thêm nút và lọc đạt **498/568** và **30/36**. Khi mở cả danh sách liên quan, số câu có nguồn tìm được tăng lên **519/568**. [Số liệu bộ 604](button-604.json)

## Khi cho hai bộ tìm kiếm xử lý mọi câu

Ở phép so sánh này, mọi câu đều được chuyển tới QLVB, kể cả khi giao diện ban đầu trả kết quả và không mời tìm thêm. BGE chấm tối đa tám ứng viên từ QLVB và ba ứng viên từ app rồi chọn năm ghi chú. Hai ngưỡng lọc ở bảng dưới đều được chọn trên bộ 604 trước khi chấm bộ 1.000.

| Cách tìm trên bộ 1.000 | Đúng mục đầu / 940 | Trong ba mục / 940 | Trong năm mục / 940 | Để trống khi thiếu nguồn / 60 |
| --- | ---: | ---: | ---: | ---: |
| QLVB | 763 | 861 | 896 | 0 |
| BGE xếp lại ứng viên của cả hai hệ, luôn hiện kết quả | **870** | **908** | **911** | 0 |
| BGE, lọc ở mức ưu tiên tìm đủ | 821 | 838 | 838 | **58** |
| BGE, lọc ở mức chặt hơn | 807 | 820 | 820 | **58** |

So với QLVB, BGE không lọc đưa thêm 17 nguồn đúng vào năm mục đầu và đẩy hai nguồn đúng ra, tăng ròng 15 câu. Theo nhóm nguồn, số câu đúng tăng từ 503 lên 515 trên 540 câu WebFAQ, từ 129 lên 130 trên 130 câu Belebele và từ 24 lên 26 trên 30 câu Đề án 06. Hai cách đều đạt 240/240 câu MLQA còn nguồn. [Bảng đối chiếu theo từng nguồn](summary-1000.json)

**Một ngưỡng hiển thị duy nhất còn buộc phải đánh đổi.** Sau khi chấm xong, thử mọi ngưỡng trên cùng thứ hạng để biết giới hạn của chính điểm tin cậy này. Nếu chỉ cho phép có gợi ý ở tối đa 9/60 câu thiếu nguồn như app mặc định, số câu đúng trong năm mục cao nhất là **857/940**. Muốn giữ mức **896/940** của QLVB, phải chấp nhận gợi ý ở ít nhất **26/60** câu thiếu nguồn. Phép tính dùng đáp án sau thử nghiệm để giải thích kết quả. Các ngưỡng đã dùng trong bảng vẫn lấy từ bộ 604. [Giới hạn trên bộ 1.000](limits-1000.json) · [Cách tính](score_limits.py)

Trên bộ 604, khi xử lý mọi câu, QLVB đạt 487/568 trong năm mục. BGE luôn hiển thị đạt 536/568. Khi chọn tham số bằng kiểm tra chéo trên năm nhóm, mức lọc ưu tiên tìm đủ đạt 514/568 và còn gợi ý ở 6/36 câu thiếu nguồn. Mức chặt hơn đạt 492/568 và còn gợi ý ở 5/36 câu. [Kết quả khi áp lại cấu hình cuối trên bộ 604](summary-604.json)

## Vì sao có nguồn nhưng người dùng gặp trang trống?

Ở bộ 1.000 câu, app hiện nút **Tìm gần đúng** 714 lần. Trong những câu còn lại, có **138 trang trống**. Kho thực tế có tài liệu cho **128** câu trong số đó. Mười câu còn lại đã được rút tài liệu. Nếu giữ điều kiện hiện nút như cũ, ngay cả khi người dùng bấm mọi lúc có thể, cách xếp hạng sau nút cũng không tiếp cận được 128 câu này.

Giao diện đọc cờ `can_expand` từ máy chủ để hiện nút. Trong nhánh tìm gần đúng, máy chủ chỉ bật cờ khi đã có ứng viên để gợi ý. Nhật ký lưu danh sách và trạng thái nút. Muốn biết từng câu trượt điều kiện lọc từ nào thì cần thêm thông tin từ lần truy vấn đó. [Điều kiện phía máy chủ](../../../apps/backend/search/services.py#L145) · [Nút trong giao diện](../../../apps/web/src/SearchScreen.tsx#L120)

Chẳng hạn, với câu số 7 của Sở Công Thương Đồng Nai, “Thẻ căn cước công dân là gì?”, app trả trang trống và không hiện nút. Khi cho bấm tìm thêm từ trang này, QLVB đưa đúng ghi chú gốc lên đầu. [Câu hỏi do Sở công bố](https://sct.dongnai.gov.vn/vi/news/De-an-06/de-an-06-cua-chinh-phu-tuyen-truyen-va-pho-bien-phap-luat-50-cau-hoi-thuong-gap-ve-de-an-06-cua-thu-tuong-chinh-phu-6051.html) · [Bản ghi trong bộ 1.000](../public-1000/positions.jsonl)

## Nếu chỉ ghép các danh sách

Giữ một mục đầu của app rồi điền kết quả QLVB cho đủ tối đa năm mục cho kết quả sau. Hạng của app lấy sau khi bấm **Tìm gần đúng** nếu có nút. Nếu app trả rỗng thì lấy kết quả QLVB ngay từ vị trí đầu.

| Bộ câu hỏi | Cách tìm | Đúng mục đầu | Đúng trong ba mục | Đúng trong năm mục | Vẫn gợi ý khi đã rút nguồn |
| --- | --- | ---: | ---: | ---: | ---: |
| 604 | QLVB | 361/568 | 451/568 | 487/568 | 36/36 |
| 604 | Một mục app rồi điền từ QLVB | 431/568 | 501/568 | 520/568 | 36/36 |
| 604 | Chỉ đổi thứ tự trong năm mục QLVB | 414/568 | 471/568 | 487/568 | 36/36 |
| 1.000 | QLVB | 763/940 | 861/940 | 896/940 | 60/60 |
| 1.000 | Một mục app rồi điền từ QLVB | 780/940 | 873/940 | 895/940 | 60/60 |
| 1.000 | Chỉ đổi thứ tự trong năm mục QLVB | 807/940 | 874/940 | 896/940 | 60/60 |

Trên bộ 1.000, việc luôn lấy một mục của app trước khi điền các mục từ QLVB đưa thêm bốn nguồn đúng vào năm mục đầu nhưng cũng đẩy năm nguồn đúng ra. Với 19 câu có đáp án “Không”, cách này và QLVB đều tìm đúng nguồn 17 lần. Trong nhóm 35 câu có đáp án “Có”, cả hai tìm đúng 34 lần.

Một cách ghép giữ được toàn bộ năm ứng viên ban đầu của QLVB. Chỉ khi mục đứng đầu của app đã nằm trong năm mục này mới đưa nó lên vị trí đầu. Trên bộ 1.000, cách đó giúp thêm 44 câu tìm đúng ngay mục đầu so với QLVB, đồng thời bảo toàn mức 896/940 trong năm mục. Trên bộ 604, số câu đúng ngay đầu tăng thêm 53. Việc đổi thứ tự không tạo được dấu hiệu để dừng khi thiếu nguồn.

## Có bao nhiêu nguồn để chọn?

Nếu lấy năm mục đầu của mỗi hệ trên bộ 1.000, hợp hai danh sách chỉ chứa đúng tài liệu ở 902/940 câu. Mốc này hơn QLVB đứng riêng sáu câu, ngay cả khi được chọn từ cả hai danh sách. Mở đến tám ứng viên QLVB và ba ứng viên app thì đúng nguồn xuất hiện ở 915/940 câu. Nếu xếp hạng hoàn hảo, cách này có thể tìm thêm tối đa 19 câu so với QLVB đứng riêng. Còn 25 câu mà phương án này không thể tìm đúng bằng cách đổi thứ tự.

## Nếu lọc bằng số từ trùng

Một phép thử nhẹ dùng 20 mục của QLVB và năm mục của app, xếp lại theo thứ hạng và tỷ lệ từ có trong ghi chú. Ngưỡng hiển thị được chọn trên bộ 604 để số gợi ý khi thiếu nguồn bằng mức 5/36 của app mặc định. Sang bộ 1.000, nó vẫn gợi ý ở **15/60** câu thiếu nguồn và chỉ tìm đúng trong năm mục ở **558/940** câu có nguồn. Mặc định của app vẫn gợi ý ở 9/60 câu. Mức trùng từ giúp giảm số gợi ý, nhưng ngưỡng đã chọn không giữ được mục tiêu trên bộ mới.

## Người dùng phải chờ bao lâu?

Với nút hiện cả ở trang trống, bộ 1.000 có **852 lượt tìm gần đúng**. Riêng bước BGE chấm lại danh sách mất **4,31 giây** ở trung vị và **7,66 giây** ở mốc 95%. Thời gian được đo trên CPU Windows sau khi nạp mô hình. Một phần thời gian hai bộ câu hỏi chạy song song trên cùng máy. [Thời gian BGE trên các lượt có nút](button-1000.json)

Ước tính từ lúc bấm đến khi có danh sách là **6,74 giây** ở trung vị và **11,41 giây** ở mốc 95%. Phép tính cộng thời gian theo từng câu từ ba lượt chạy riêng của app, QLVB và BGE. Với trang trống được thêm nút, chỉ cộng QLVB và BGE. Nút hiện tại của app trong lần đo trước có trung vị **2,98 giây** và mốc 95% **4,23 giây** trên 714 lượt. Thời gian bấm trong giao diện mới và thời gian người dùng đọc cần đo khi tích hợp. Phí API bên ngoài là **0 USD/lượt** vì mô hình và chỉ mục đều chạy tại máy. [Số đo ban đầu của app và QLVB](../public-1000/KET_QUA.md)

Cả 60 câu rút nguồn đều thuộc MLQA. Một gợi ý ở các câu này nghĩa là hệ thống vẫn hiện tài liệu dù đoạn gốc đã được giữ ngoài kho. Các tỷ lệ đo trên kho thử có nguồn công khai. Mức cải thiện trong kho cá nhân và tỷ lệ người dùng thực sự bấm xem thêm vẫn cần đo riêng.
