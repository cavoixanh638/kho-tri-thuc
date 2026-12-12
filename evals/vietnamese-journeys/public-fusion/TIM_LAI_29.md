# Tìm lại 29 ghi chú bằng câu hỏi gốc

**Đúng ghi chú trong năm mục ở 920/940 câu (97,87%), tăng từ 911/940 (96,91%).** Bản thử tìm lại 9 trong 29 câu từng trượt và giữ đủ 911 câu từng đúng. Người dùng chỉ nhập câu hỏi ban đầu. Năm ghi chú tìm lại xuất hiện ở hạng 4 và bốn ghi chú ở hạng 5. Lợi ích chỉ xuất hiện khi người dùng xem đến hai vị trí này. [Số liệu và mã từng câu](context-summary-1000.json)

Phép thử ngày 03/12/2026 dùng nguyên văn 1.000 câu hỏi tiếng Việt. Kho có ghi chú gốc cho 940 câu. Với 60 câu còn lại, người dựng bộ thử đã rút tài liệu chứa đáp án. Một lượt đạt khi mã ghi chú do nguồn công bố xuất hiện trong tối đa năm mục người dùng có thể mở. Vì thế, câu hỏi có đáp án **Không** vẫn được chấm như một câu có nguồn. [Bộ câu hỏi và tiêu chí chấm](../public-1000/README.md)

| Cách chọn ghi chú khi người dùng mở đủ năm mục | Đúng ở mục đầu / 940 | Đúng trong ba mục / 940 | Đúng trong năm mục / 940 | Tìm thêm / mất so với mốc gần nhất |
| --- | ---: | ---: | ---: | ---: |
| Bộ ghép app–QLVB trước đây | 870 | 908 | 911 | 3 / 3 |
| Lần thử gần nhất | 871 | 907 | 911 | — |
| Ghép hai danh sách đã có | 871 | 907 | 914 | 3 / 0 |
| Đọc thêm ghi chú, chỉ dùng văn bản | 871 | 907 | 916 | 5 / 0 |
| Đọc thêm và dùng từ trong đường dẫn trang gốc | 871 | 907 | **920** | **9 / 0** |

Hai mốc 911 trượt 29 câu mỗi mốc, trong đó có 26 câu trùng nhau. Bản 920 giữ được cả 911 câu đúng của **từng** mốc. So với lần gần nhất, cả chín câu lấy lại đều thuộc WebFAQ, đưa kết quả nguồn này từ 514 lên 523/540. Còn trượt 17 câu WebFAQ và ba câu Đề án 06 của Đồng Nai. Cả 19 câu có đáp án **Không** đều tìm được ghi chú trong ba mục đầu, 16 câu tìm được ngay ở mục đầu. Khi người dùng chủ động mở đủ năm mục, cả 60 câu đã rút nguồn vẫn nhận gợi ý ở tất cả các cách. [Đếm theo nguồn, loại câu và từng cặp kết quả](context-summary-1000.json)

Trên bộ 604, bản chính đạt 561/568, tìm thêm 13 và mất 0 so với mốc gần nhất 548/568. Thêm đường dẫn cho cùng kết quả với cách chỉ đọc văn bản ở bộ này. Cả hai bộ đã được dùng trong các nghiên cứu trước. Nhóm đã xem 29 ca trượt trước khi thiết kế lần thử này, rồi khóa quy tắc ở `ebe180a` trước khi chấm. Mức tăng 0,96 điểm phần trăm và việc giảm 31% số ca trượt mô tả bộ 1.000 hiện có. Khả năng giữ mức tăng trên lượt tìm mới của người dùng vẫn cần một phép đo độc lập. [Kết quả trên 604](context-summary-604.json) · [Quy tắc đã khóa](context-protocol.json)

## Điểm nào khiến 29 câu bị trượt?

Trong **22 câu**, bước đọc kỹ chưa từng nhận được ghi chú gốc. Có **17/22** ghi chú vốn nằm trong 25 kết quả tìm theo nghĩa của BGE-M3. Quy trình trước chỉ lấy hai mục đầu từ danh sách đó để bổ sung cho bộ đọc. Ở **bốn câu**, bộ đọc đã nhận được ghi chú gốc nhưng xếp nó ở hạng 6, 7, 7 hoặc 9. **Ba câu** còn lại đi nhánh trả nhanh. [Đối chiếu câu hỏi, nội dung hai ghi chú và vị trí bị loại của từng ca](DOI_CHIEU_29.md)

Ví dụ, câu hỏi nhắc tên khách sạn Apple Haus nhưng ghi chú chỉ nói trẻ từ 13 tuổi được tính giá như người lớn. Một ghi chú của khách sạn khác cũng nói về điều kiện nhận phòng. Người đọc cần biết đoạn đó thuộc khách sạn nào. Bản mới vẫn trượt câu Apple Haus. Với câu về thời gian cấp visa New Zealand, hai ghi chú lấy từ cùng một bài lại nói về hai thời hạn khác nhau. Bản mới lấy lại được đoạn nói về thời gian xử lý hồ sơ ở hạng 4. [Bảng đối chiếu nội dung](DOI_CHIEU_29.md) · [Hạng sau khi tìm lại](context-summary-1000.json)

| Điểm bị loại ở mốc gần nhất | Số câu | Đã tìm lại | Còn trượt |
| --- | ---: | ---: | ---: |
| Ghi chú gốc chưa được đọc kỹ | 22 | 4 | 18 |
| Đã đọc đúng ghi chú, xếp thấp hơn hạng 5 | 4 | 2 | 2 |
| Trả nhanh, bỏ qua danh sách đọc kỹ | 3 | 3 | 0 |

Bản mới đưa 14 trong 22 ghi chú trước đây bị bỏ qua vào bước đọc kỹ. Bốn ghi chú lên được trang kết quả. Mười ghi chú đã được đọc vẫn đứng ngoài năm mục, tám ghi chú còn lại tiếp tục vắng ở bước đọc. Việc đưa được nguồn tới bộ đọc và việc đưa nó lên trang là hai chỗ còn mất kết quả. [Dữ liệu hạng và điểm từng câu](context-replay.zip)

So giữa các cách, ghép danh sách đủ để lấy lại ba câu về visa New Zealand, giày Nike và bảo hành lò vi sóng. Đọc thêm văn bản lấy lại hai câu về lợi ích học IELTS và dịch vụ cho doanh nghiệp ở Carambola Bungalow. Dùng thêm từ trong đường dẫn tìm lại bốn câu về thay ron tủ lạnh ở Nhà Bè, phim cách nhiệt ở Bạc Liêu, tiện ích của Hotel Landsitz Pichlschloss và điểm IELTS khi du học Singapore. Trong bốn câu này, cách chỉ dùng văn bản đều xếp ghi chú gốc ngoài năm mục. [So sánh từng câu giữa ba cách](context-summary-1000.json)

## Ba cách đã thử

1. **Ghép hai danh sách đã có.** Giữ ba kết quả đầu của lần thử gần nhất. Điền hai chỗ còn lại bằng các ghi chú đứng cao trong danh sách app–QLVB của lần trước, bỏ mã trùng. Cả hai danh sách đã có sẵn trong phép chấm lại. Nếu tích hợp vào app, nhánh trả nhanh cũng cần tính hoặc lưu sẵn danh sách thứ hai.
2. **Đọc thêm ghi chú.** Khi danh sách ban đầu còn phân vân hoặc có điểm thấp, lấy thêm ứng viên bằng cách đối chiếu từng phần của câu hỏi với các đoạn trong ghi chú. Với mỗi ứng viên được chọn, bộ đọc BGE chấm lại câu hỏi cùng văn bản gốc. Ba vị trí đầu vẫn được giữ. Ở nhánh trả nhanh, hai vị trí sau lấy theo cách ghép trên.
3. **Đọc thêm và dùng tên bài trong đường dẫn.** Ngoài phần chữ ở cách 2, lấy các từ có nghĩa trong đường dẫn của trang đã lưu để nhận diện sản phẩm, địa danh hoặc bài viết. Người dùng chỉ nhập câu hỏi gốc. Đây là cách được chọn làm phép thử chính trước khi chấm kết quả. [Quy tắc đã khóa](context-protocol.json) · [Cách xếp các ghi chú](context_search.py) · [Cách so từng phần của câu hỏi](token_match.py)

Trong 940 ghi chú, 656 có đường dẫn cho biết thêm thông tin. Có hai đường dẫn chỉ gồm từ chung, 42 ghi chú khớp với nhiều trang nên được bỏ qua khi lấy thông tin này, và 240 ghi chú thiếu đường dẫn trang gốc. Khi đường dẫn chép lại toàn bộ hoặc gần như toàn bộ câu hỏi theo quy tắc đối chiếu cụm từ, bước xếp hạng bỏ qua phần đường dẫn cho riêng cặp đó. Quy tắc đã loại 20 cặp thuộc 17 câu hỏi. Trọng số của trường này được chọn trên **300 câu WebFAQ khác**, có thêm 500 ghi chú gây nhiễu. Câu hỏi, nội dung, URL và tên miền dùng để chọn trọng số đều tách khỏi hai bộ đánh giá. Riêng phép tìm bằng từ khóa trên 300 câu tăng từ 255 lên 273 câu đúng trong năm mục. [Cách khôi phục địa chỉ từ nguồn công khai](source_context.py) · [Cách tạo bộ 300](context_development.py) · [Kết quả chọn trọng số](context-weight.json)

## Thời gian xử lý và các phép đối chứng

Trên CPU Intel i5-12400, mã hóa 1.105 đoạn của 940 ghi chú mất 203 giây. Sau khi có véc-tơ ghi chú và câu hỏi, riêng bước đối chiếu từng phần mất trung vị 19 ms và 95% lượt hoàn thành trong 32 ms. Bản chính còn đọc kỹ 3.502 cặp câu hỏi – ghi chú mới ở 333 lượt cần xét thêm. Thời gian đo theo lô gồm cả các cách đem so sánh. Thời gian người dùng chờ từ lúc bấm đến khi thấy kết quả của cách mới vẫn chưa được đo trực tiếp trong app. Mô hình chạy trên máy, phí API ngoài của phép thử cục bộ là 0 USD. [Dữ liệu đo bằng CPU](context-replay.zip)

Ngày 04/12/2026, phép thử miễn phí bằng ô tìm tệp trên web của Google Drive đã chấm đủ 1.000 câu trên cùng 940 ghi chú. Trong 20 câu bản thử tìm sâu còn trượt, Drive tìm thêm 0 câu khi nhận nguyên câu hỏi và 1 câu khi chương trình tự chọn một từ khóa. [Kết quả Google Drive](GOOGLE_DRIVE_MIEN_PHI.md)

Tính đến 04/12/2026, phép đo Google Cloud Agent Search Standard vẫn ở trạng thái **NOT_RUN**. Dữ liệu và bộ chấm đã được kiểm tra trên máy. Dự án thử cần liên kết Cloud Billing để bật dịch vụ. [Cấu hình, trạng thái và cách chấm Google Cloud Agent Search](DOI_CHIEU_GOOGLE.md)

## Chấm lại từ dữ liệu công bố

Dựng hai tệp kho theo hướng dẫn của [bộ 604](../public-web/README.md) và [bộ 1.000](../public-1000/README.md). Chạy từ thư mục gốc của repo bằng Python có NumPy. Ba gói nén chứa thứ hạng và điểm đã đo. Lệnh dưới đây dựng lại danh sách người dùng thấy từ các điểm đó, rồi mới đưa đáp án vào để đếm.

```powershell
$dir = 'evals/vietnamese-journeys/public-fusion'
$tmp = 'tmp/context-replay'
Expand-Archive "$dir/replay-inputs.zip" "$tmp/base" -Force
Expand-Archive "$dir/wide-replay.zip" "$tmp/wide" -Force
Expand-Archive "$dir/context-replay.zip" "$tmp/new" -Force
foreach ($n in @(1000, 604)) {
    $bank = if ($n -eq 1000) { 'tmp/public-1000/corpus.json' } else { 'tmp/public-vi/corpus.json' }
    $refs = @('--corpus', $bank, '--baseline', "$tmp/wide/expanded-results-$n.json", '--previous', "$tmp/wide/results-$n.json")
    python "$dir/context_search.py" predict @refs --signals "$tmp/base/signals-$n.json" --wide "$tmp/wide/wide-$n.json" --extra "$tmp/wide/extra-$n.json" --fields "$tmp/new/fields-$n.json" --tokens "$tmp/new/token-$n.json" --scores "$tmp/new/context-scores-$n.json" --out "$tmp/pages-$n.json"
    python "$dir/context_grade.py" @refs --predictions "$tmp/pages-$n.json" --out "$tmp/summary-$n.json"
}
```

Để tính lại điểm từ văn bản, `source_context.py` khôi phục địa chỉ trang theo nội dung ghi chú trong bản phát hành của nguồn, `context_fields.py collect` xếp ghi chú theo từ ngữ, `token_match.py` tính điểm khớp theo từng phần của câu hỏi và `context_search.py collect` chạy bộ đọc cho các ứng viên mới. Tham số đường dẫn của mỗi bước có trong `--help`. Bước so từng phần dùng cùng bộ mã hóa BGE-M3 đã kiểm tra ở phép thử trước và trọng số ColBERT do BAAI phát hành. [Cách dựng bộ mã hóa](wide_encode.py) · [Trọng số ColBERT đã dùng](https://huggingface.co/BAAI/bge-m3/blob/5617a9f61b028005a4858fdac845db406aefb181/colbert_linear.pt)
