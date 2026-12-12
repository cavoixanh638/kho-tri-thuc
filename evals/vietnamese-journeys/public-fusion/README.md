# Ghép kết quả của Kho Tri Thức và QLVB

Ngày 12/12/2026, đã tích hợp tìm sâu vào nút **Tìm nguồn khác**. Khi bị chặn mạng, ứng dụng giữ mốc **920/940** trong năm gợi ý. So với bản nghiên cứu, nút tìm thêm một câu và mất một câu. Trang mặc định khớp bản cũ ở 1.000/1.000 lượt. [Kết quả đo trên app và cách chấm lại](TIM_SAU_NGOAI_TUYEN.md)

Ngày 08/12/2026, thử giữ bốn gợi ý đầu của app và dùng Google Drive cho vị trí cuối. Danh sách ghép đạt 920/940 khi Drive nhận nguyên câu hỏi. Khi Drive nhận từ khóa, danh sách ghép tìm thêm một câu nhưng mất bốn câu từng đúng, còn 917/940. [Phép so sánh với cùng năm vị trí](GOOGLE_DRIVE_MIEN_PHI.md)

Ngày 04/12/2026, đã đối chiếu đủ 1.000 câu trên cùng 940 ghi chú bằng ô tìm tệp trên web của Google Drive với chi phí API 0 đồng. Trong 20 câu bản thử tìm sâu còn bỏ sót, Drive tìm thêm 0 câu bằng câu hỏi nguyên văn và 1 câu bằng từ khóa. [Kết quả trên 940 ghi chú, thời gian chờ và dữ liệu chấm lại](GOOGLE_DRIVE_MIEN_PHI.md)

Ngày 03/12/2026, bản thử chỉ dùng câu hỏi gốc tìm đúng ghi chú trong năm mục ở **920/940 câu**, lấy lại **9 trong 29 câu trượt** và giữ toàn bộ 911 câu đã đúng. Cách chỉ đọc văn bản đạt 916. Dùng thêm từ trong đường dẫn của trang gốc tìm lại bốn câu nữa. [Chín câu tìm lại và kết quả chấm đủ 1.000 câu](TIM_LAI_29.md)

Phép đối chứng Google Cloud Agent Search Standard vẫn ở trạng thái **NOT_RUN** tính đến 04/12/2026. Dự án thử cần liên kết Cloud Billing để bật dịch vụ. [Trạng thái Google Cloud Agent Search](DOI_CHIEU_GOOGLE.md)

Ngày 02/12/2026, thử tìm theo nghĩa và từ khóa trên toàn kho, sau đó chỉ đọc kỹ các câu còn phân vân. Trên 1.000 câu, quy trình trả ngay một ghi chú ở 667 lượt và đúng 662 lượt. Trước khi người dùng mở thêm, cách mới tìm đúng ở 854/940 câu có nguồn, còn gợi ý ở 5/60 câu đã rút nguồn. [Số liệu theo nguồn, thời gian và chi phí](TIM_TREN_TOAN_KHO.md)

Ngày 02/12/2026, tên website giúp bộ ghép tìm lại 10 trong 29 câu còn trượt. Nút **Tìm nguồn khác** trong app dùng tìm kiếm cục bộ tìm lại 5 câu trong cùng nhóm. [Thử thêm một chi tiết còn nhớ](CHI_TIET_CON_NHO.md)

Ngày 01/12/2026, nhóm thử tiếp việc cho người dùng mở danh sách ghép ngay cả khi app đã trả kết quả, rồi đo liệu tìm thêm ngoài danh sách có đưa được đúng nguồn vào năm mục đầu. [Khi người dùng muốn tìm một nguồn khác](HOI_Y_TIM_NGUON.md)

Phép thử dùng hai kho riêng. Bộ 604 câu dùng để chọn trọng số và ngưỡng dừng. Bộ 1.000 câu dùng để kiểm tra các tham số đã khóa. Các kết quả cũ của hai hệ thống trên bộ 1.000 đã được công bố trước phép thử này. [Kết quả so sánh](KET_QUA.md) · [Bộ 604](../public-web/README.md) · [Bộ 1.000](../public-1000/README.md)

## Ba cách kết hợp

1. Giữ nguồn đứng đầu của app sau khi bấm **Tìm gần đúng** nếu có nút, rồi điền các vị trí còn lại theo thứ tự QLVB. Nếu app trả rỗng thì bắt đầu ngay từ QLVB. Danh sách chứa tối đa năm mã khác nhau.
2. Lấy tám ứng viên đầu của QLVB và ba ứng viên đầu của app sau bước gần đúng. Loại mã trùng. Mô hình BGE đang dùng trong app chấm từng cặp câu hỏi – ghi chú. Đầu vào của mỗi ghi chú gồm tiêu đề, mô tả và nội dung đang có trong kho. Điểm sắp xếp bằng điểm BGE cộng phần ưu tiên cho thứ hạng của mỗi nguồn. Phần ưu tiên bằng trọng số chia cho căn bậc hai của thứ hạng, bằng 0 nếu ghi chú vắng trong 25 hạng đầu. Chỉ hiển thị năm mục. [Mô hình BGE và cách tính điểm theo cặp](https://huggingface.co/BAAI/bge-reranker-v2-m3)
3. Dùng cùng danh sách ở cách 2, thêm một bước quyết định có hiển thị gợi ý hay dừng và báo chưa đủ căn cứ. Cả năm vị trí đều chịu điều kiện này. Một câu mà hệ thống dừng sẽ nhận 0 điểm tìm thấy nguồn, kể cả khi nguồn thật có trong kho.

Sau khi thấy cách 1 có thể đẩy nguồn đứng thứ năm ra khỏi danh sách, phép thử kiểm thêm một cách ghép giữ nguyên năm mục của QLVB. Cách này chỉ đưa mục đầu của app lên trước nếu nó đã có trong năm mục. Việc giữ điểm tìm thấy trong năm mục đúng theo cách xây dựng. Mức tăng ở mục đầu là số quan sát trên hai bộ đã có.

## Người dùng có bấm tìm thêm được không?

Một phép đo cho thuật toán xếp lại mọi câu. Hai phép đo khác giữ màn hình đầu của app và chỉ thay danh sách người dùng thấy sau khi bấm **Tìm gần đúng**. Cách thứ nhất giữ điều kiện hiện nút của app. Cách thứ hai cho hiện nút cả khi trang mặc định trống. Ở cả hai phép đo, giả định người dùng bấm mỗi khi được mời. Các câu còn lại giữ nguyên danh sách mặc định. Tệp ghi nhận lượt tìm ban đầu cho biết nút thực sự xuất hiện ở câu nào. Trên trang trống được thêm nút, ứng viên ban đầu đều lấy từ QLVB, vì app chưa từng trả danh sách gần đúng ở những câu đó. [Quy trình chấm theo nút bấm](button_flow.py)

## Cách chọn tham số

Trên bộ 604, thử trọng số 0, 1 và 3 cho mỗi hệ. Chọn cặp có tổng số câu đúng ở vị trí 1, trong ba vị trí và trong năm vị trí cao nhất. Nếu bằng điểm thì ưu tiên đúng trong năm mục, sau đó ở mục đầu và cuối cùng là tổng trọng số nhỏ hơn.

Mức tin cậy ước lượng khả năng có tài liệu đối chiếu trong năm ứng viên. Mô hình hồi quy logistic dùng điểm BGE của mục đầu và khoảng cách tới điểm cao nhất trong các mục còn lại. Nó xét thêm mức khớp từ của câu hỏi với mục đầu, với mục khớp nhất trong năm mục và với từ vựng của cả kho. Giá trị cuối cùng ghi nhận liệu cả hai hệ có cùng xếp mục đầu vào nhóm năm hay không. Từ hiếm có trọng số cao hơn. Từ vắng trong kho vẫn tính vào mẫu số. [Cách tính độ khớp từ](terms.py)

Chia bộ 604 thành năm phần theo ghi chú làm căn cứ để các câu dùng chung một ghi chú nằm cùng phần. Khi lấy điểm để chọn ngưỡng, cả trọng số xếp hạng lẫn mô hình hồi quy đều được chọn bằng bốn phần còn lại. Trước khi chuyển sang bộ 1.000, chương trình ước lượng lại trọng số một lần trên cả bộ 604. Hai ngưỡng được lưu cùng trọng số, phiên bản mã và mã kiểm SHA-256. Khi chấm bộ 1.000, tệp chính sách phải khớp mã đã khóa.

- **Ưu tiên tìm đủ.** Mốc đối chiếu ở từng độ sâu là số câu đúng cao nhất trong bốn cách đã công bố trước đây (mặc định, tìm gần đúng của app, QLVB và ghép ba mục app với hai mục QLVB). Trong các ngưỡng đạt cả ba mốc trên bộ 604 ở lượt kiểm chéo, chọn ngưỡng ít gợi ý nhất khi thiếu nguồn. Nếu ngay cả việc luôn hiển thị cũng không đạt thì dùng chế độ luôn hiển thị và ghi rõ trong kết quả hiệu chỉnh.
- **Ưu tiên biết dừng.** Trên số liệu chọn ngưỡng, cho phép tối đa số câu thiếu nguồn vẫn có gợi ý của tìm mặc định. Trong giới hạn này, chọn ngưỡng giữ nhiều câu có nguồn trong năm mục nhất. Khi bằng điểm, ưu tiên tìm đúng ở mục đầu rồi ở ba mục đầu.

Chương trình dùng đáp án của bộ 604 trong bước học và chấm. Khi xếp kết quả hay quyết định dừng cho một câu mới, đầu vào chỉ có truy vấn, ghi chú trong kho, thứ hạng và điểm mô hình. Việc giữ lại tài liệu, loại đáp án, tên bộ nguồn và mã ghi chú dùng để chấm đều không phải tín hiệu để quyết định hiển thị.

## Chạy lại

Để kiểm lại các con số, dùng Python có NumPy và dựng hai tệp `corpus.json` theo hướng dẫn của [bộ 604](../public-web/README.md) và [bộ 1.000](../public-1000/README.md). Gán đường dẫn đến hai tệp đó cho `$corpus604` và `$corpus1000`. Gói [dữ liệu chấm lại](replay-inputs.zip) lưu mã ứng viên, thứ hạng, điểm mô hình, thời gian chấm và các tham số đã khóa. Chạy từ thư mục gốc repo.

```powershell
$dir = 'evals/vietnamese-journeys/public-fusion'
$saved = 'tmp/fusion-replay'
Expand-Archive -LiteralPath "$dir/replay-inputs.zip" -DestinationPath $saved
python "$dir/replay.py" evaluate --corpus $corpus604 --signals "$saved/signals-604.json" --config "$saved/policy.json" --out "$saved/result-604.json" --positions "$saved/positions-604.json"
python "$dir/replay.py" evaluate --corpus $corpus1000 --signals "$saved/signals-1000.json" --config "$saved/policy.json" --out "$saved/result-1000.json" --positions "$saved/positions-1000.json"
python "$dir/button_flow.py" --corpus $corpus604 --app evals/vietnamese-journeys/public-web/positions.jsonl --positions "$saved/positions-604.json" --signals "$saved/signals-604.json" --out "$saved/button-604.json"
python "$dir/button_flow.py" --corpus $corpus1000 --app evals/vietnamese-journeys/public-1000/positions.jsonl --positions "$saved/positions-1000.json" --signals "$saved/signals-1000.json" --out "$saved/button-1000.json"
python "$dir/score_limits.py" --corpus $corpus1000 --signals "$saved/signals-1000.json" --config "$saved/policy.json" --out "$saved/limits-1000.json"
```

Trường `second_click_after_coverage_gate` cho biết điều gì xảy ra khi người dùng chủ động xem năm tài liệu có điểm thấp sau thông báo chưa đủ căn cứ. Chương trình `score_limits.py` đếm kết quả tại mọi ngưỡng trên điểm tin cậy đầy đủ, giữ nguyên thứ hạng và xử lý nhóm bằng điểm cùng lúc. Kết quả này chỉ dùng để mô tả giới hạn trên bộ đã chấm.

Để tính điểm BGE từ đầu, cần thêm môi trường backend có Django, ONNX Runtime, tokenizers và đúng các tệp mô hình do app xác minh. Biến `$corpus`, `$app`, `$qlvb` trỏ tới tệp kho và hai bản ghi tìm kiếm đầy đủ của cùng lượt đo. Tệp app có trang đầu và kết quả sau khi bấm nếu có nút. Tệp QLVB có thứ tự các ứng viên trước khi cắt xuống năm mục.

```powershell
$dir = "evals/vietnamese-journeys/public-fusion"
python "$dir/encode_pool.py" --corpus $corpus --app $app --qlvb $qlvb --model-dir $env:SEARCH_BGE_MODEL_DIR --out $scores
python "$dir/replay.py" extract --corpus $corpus --app $app --qlvb $qlvb --bge $scores --out $signals
```

Thực hiện hai lệnh trên cho từng bộ. Sau đó chạy `fit` đúng một lần cho bộ 604, và truyền cùng tệp `$policy` khi gọi `evaluate` cho hai bộ.

```powershell
python "$dir/replay.py" fit --corpus $corpus604 --signals $signals604 --out $policy
python "$dir/replay.py" evaluate --corpus $corpus1000 --signals $signals1000 --config $policy --out $result1000
```
