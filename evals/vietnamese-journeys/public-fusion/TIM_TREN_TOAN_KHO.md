# Tìm trên toàn kho và chỉ đọc kỹ những câu khó

**Khi bấm Tìm nguồn khác, quy trình thử đưa đúng ghi chú vào kết quả ở 854/940 câu (90,9%). Nút trong app đạt 748/940 (79,6%) trên cùng câu hỏi.** Khi đã rút ghi chú gốc, quy trình thử vẫn gợi ý ở 5/60 câu, so với 53/60 của app. Người dùng có thể chủ động xem thêm tối đa năm nguồn. Khi mở hết, cách mới và bộ ghép app–QLVB trước đây cùng đạt 911/940. Cả hai đều hiện gợi ý ở 60/60 câu đã rút nguồn. [Đối chiếu từng cách](wide-expanded-1000.json) · [Kết quả các cách tìm trước](wide-summary-1000.json)

## Người dùng sẽ thấy gì?

Ví dụ người dùng chỉ nhớ ý và bấm **Tìm nguồn khác**. Hệ thống dùng nguyên câu họ đã gõ để tìm trên toàn bộ ghi chú. Nó so cả ý nghĩa lẫn từ ngữ trong từng đoạn. Nếu kết quả đứng đầu đủ tin cậy, hệ thống đưa ra một ghi chú để người dùng mở ngay. Nếu còn phân vân, nó đọc kỹ các ghi chú phù hợp nhất. Khi bằng chứng yếu, trang đầu báo chưa đủ căn cứ. Người dùng vẫn có thể mở danh sách liên quan. Tính cả ghi chú đã hiện, họ xem tối đa năm nguồn cho câu đó. Đây là quy trình đã chạy trong môi trường thử. Nút hiện tại trong app là mốc đối chiếu. [Quy tắc trả kết quả](wide_policy.py) · [Quy tắc khi mở thêm](wide-expand-protocol.json)

Trong 1.000 câu, **667 câu nhận ngay một ghi chú và 662 lần ghi chú đó đúng**. Trong năm lần còn lại, bốn lần chọn nhầm ghi chú và một lần kho đã thiếu nguồn. Hệ thống đọc kỹ 333 câu còn lại, đưa gợi ý cho 206 câu và tìm đúng nguồn ở 192 câu trong số đó. Nó dừng ở 127 câu, gồm 55 câu đã rút nguồn và 72 câu vẫn có nguồn. [Số lượt theo cách xử lý](wide-expanded-1000.json)

## Đúng nguồn ở bao nhiêu câu?

940 câu có nguồn trong kho. 60 câu khác đã được rút ghi chú gốc để xem hệ thống có biết dừng hay không. Bảng đếm số câu xuất hiện đúng ghi chú gốc, chưa đánh giá khả năng tự trả lời hay chứng minh đáp án. Mọi cách tìm trong bảng đều dùng câu hỏi gốc, không thêm tên website. [Nguồn dữ liệu và cách chấm](../public-1000/README.md)

| Cách tìm | Đúng ngay mục đầu / 940 | Đúng trong tối đa năm mục / 940 | Tìm đúng nguồn cho câu có đáp án “Không” / 19 | Vẫn gợi ý khi đã rút nguồn / 60 |
| --- | ---: | ---: | ---: | ---: |
| Nút Tìm nguồn khác trong app | 739 | 748 | 13 | 53 |
| Bộ ghép cũ, chỉ hiện khi đủ căn cứ | 820 | 839 | 16 | 7 |
| Quy trình mới, kết quả sau khi bấm | **839** | **854** | **16** | **5** |
| Bộ ghép cũ, mở cả năm | 870 | 911 | 18 | 60 |
| Quy trình mới, mở cả năm | **871** | **911** | **19** | **60** |

So từng câu với nút app, quy trình mới tìm thêm 112 và mất 6, tăng ròng **106 câu**. Trong 940 câu có nguồn, app có 101 lần đưa danh sách thiếu ghi chú đúng và 91 lần để trống. Cách mới giảm hai số này xuống 14 và 72. So với bộ ghép cũ đã biết dừng, cách mới tìm thêm 28 và mất 13, tăng ròng **15 câu**. [Đối chiếu theo cặp](wide-expanded-1000.json)

| Nguồn | Số câu còn ghi chú | Nút app | Cách mới sau khi bấm | Tìm thêm / mất đi so với nút app |
| --- | ---: | ---: | ---: | ---: |
| WebFAQ | 540 | 390 | 466 | 80 / 4 |
| MLQA | 240 | 219 | 238 | 20 / 1 |
| Belebele | 130 | 116 | 124 | 9 / 1 |
| Hỏi đáp của Sở Công Thương Đồng Nai | 30 | 23 | 26 | 3 / 0 |

**Trong 29 câu bộ ghép cũ bỏ sót**, mở cả năm theo cách mới tìm lại ba câu, gồm hai câu WebFAQ và một câu Đồng Nai. Đồng thời, ba câu WebFAQ từng có kết quả đúng lại trượt. Cả ba nguồn mới bù vừa đủ ba nguồn mất. Thử nghiệm trước từng đạt 921/940 khi được cung cấp đúng tên website. Con số đó có thêm thông tin đầu vào. [Mã ba câu tìm lại](wide-expanded-1000.json) · [Phép thử có tên website](CHI_TIET_CON_NHO.md)

## Phần nào tạo ra khác biệt?

Ở 192 câu nút app bỏ sót, danh sách tra theo nghĩa của QLVB đã chứa ghi chú đúng ở 167 câu trong tám vị trí đầu và 187 câu trong 25 vị trí đầu. Điều này dẫn tới thay đổi ở bước tìm ứng viên. Mỗi ghi chú được chia thành các đoạn và tính trước véc-tơ BGE-M3. Khi có câu hỏi, hệ thống tính một véc-tơ mới, lấy các đoạn gần nghĩa, tìm thêm các đoạn khớp từ bằng BM25 rồi gộp theo mã ghi chú. Riêng bước tìm nhanh toàn kho đưa đúng nguồn vào năm mục đầu ở 881/940 câu, nhưng gợi ý cả 60/60 câu thiếu nguồn. [Kết quả từng bước](wide-summary-1000.json) · [Mô hình của BAAI](https://huggingface.co/BAAI/bge-m3)

Ở câu khó, bộ đọc cục bộ chấm từng cặp câu hỏi và ghi chú lấy từ app, QLVB và hai danh sách tìm nhanh. Việc thêm ứng viên mới khiến trang có lọc tìm thêm một câu và mất một câu so với khi chỉ đọc ứng viên cũ, cùng đạt 854/940. Khi mở hết năm mục, việc đọc thêm tìm lại ba câu trên nhánh khó. Việc mở đủ năm thay vì dừng ở một ghi chú tìm lại một câu nữa trên nhánh nhanh. [Số cặp đọc thêm và kết quả theo câu](wide-replay.zip)

Quy tắc chọn giữa trả một ghi chú, đọc thêm và báo chưa đủ căn cứ được khóa trên 604 câu từ bộ phát triển. Các câu chung ghi chú được xếp cùng nhóm khi kiểm tra chéo. Để học cách biết dừng, bước huấn luyện còn thử bỏ ghi chú đúng khỏi danh sách ứng viên ở 566 câu phát triển. Khi tìm trên bộ 1.000, thuật toán chỉ dùng câu hỏi và các ghi chú trong kho. Hai bộ không trùng câu hỏi hay đoạn nguồn đối chiếu. Bộ 1.000 đã được dùng trong các thử nghiệm trước. Cả 60 câu rút nguồn đều thuộc MLQA, nên kết quả biết dừng ở các nguồn khác vẫn cần đo riêng. [Quy tắc đã khóa trước khi chấm 1.000 câu](wide-policy.json) · [Kết quả bộ phát triển](wide-expanded-604.json)

## Thời gian chờ và chi phí

Trên CPU Intel i5-12400, chuẩn bị véc-tơ cho 940 ghi chú mất **207 giây**. 1.105 đoạn chiếm **4,53 MB** dữ liệu véc-tơ. Trên 40 câu chọn bằng mã câu, mỗi câu được mã hóa lại riêng. Khi mô hình đã nạp, thời gian xử lý trung vị của quy trình đầy đủ là **0,060 giây**, trung bình **1,19 giây**, mức mà 95% lượt hoàn thành là **4,86 giây**. Trong 15 lượt thực sự cần đọc kỹ, trung vị là **3,45 giây**. Hai mô hình chạy chung dùng tối đa khoảng **3,14 GiB RAM**. [Số đo từng lượt](wide-latency-40.json)

Trên đủ 1.000 câu, quy trình đọc **3.279 cặp câu hỏi và ghi chú**, giảm **62,4%** so với 8.718 cặp nếu lúc nào cũng dùng bộ ghép cũ. Phí API ngoài **0 USD/lượt**. Phép thử chưa đo điện năng. Đồng hồ bao gồm mã hóa câu hỏi, dò toàn kho và chấm lại ứng viên bằng mô hình thật. Ở nhánh đọc kỹ, danh sách ứng viên ban đầu của app/QLVB lấy từ lượt chạy đã lưu. Thời gian truy vấn PostgreSQL và QLVB trực tiếp, truyền mạng và vẽ giao diện nằm ngoài số đo. Mốc 6,36 giây của nút app được đo qua API, có phạm vi đo khác. [Cách đo](wide_latency.py) · [Phạm vi của phép đo nút app](CHI_TIET_CON_NHO.md)

## Áp dụng cho app

Phương án đáng đưa vào thử trên **Tìm nguồn khác** là chuẩn bị chỉ mục khi lưu hoặc sửa ghi chú và cho người dùng mở rộng khi muốn. Lượt tìm mặc định tiếp tục dùng cơ chế hiện tại. Để đo thời gian người dùng thực sự chờ, bản tích hợp cần lấy ứng viên trực tiếp, giới hạn theo quyền xem và nhóm đang chọn, loại ghi chú đã xóa hoặc có chỉ mục cũ, rồi chạy lại qua API. Các số ở trên thuộc bản thử trên kho công khai. [Luồng hiện tại của nút trong app](../../../apps/backend/search/related_sources.py)

## Chạy lại phép đối chiếu

Dựng hai tệp corpus theo hướng dẫn của [bộ 604](../public-web/README.md) và [bộ 1.000](../public-1000/README.md). Chạy từ thư mục gốc của repo bằng Python có NumPy. Các tệp nén chứa mã ghi chú, thứ hạng, điểm đã đo và kết quả từng câu. Lệnh sau tính lại cả hai bảng cho bộ 1.000.

```powershell
$dir = 'evals/vietnamese-journeys/public-fusion'
$tmp = 'tmp/wide-replay'
Expand-Archive "$dir/replay-inputs.zip" "$tmp/base" -Force
Expand-Archive "$dir/expert-replay.zip" "$tmp/expert" -Force
Expand-Archive "$dir/detail-replay.zip" "$tmp/native" -Force
Expand-Archive "$dir/wide-replay.zip" "$tmp/wide" -Force
$bank = 'tmp/public-1000/corpus.json'
$common = @('--corpus', $bank, '--signals', "$tmp/base/signals-1000.json", '--wide', "$tmp/wide/wide-1000.json", '--policy', "$dir/wide-policy.json")
python "$dir/wide_evaluate.py" @common --prior "$tmp/expert/expert-rows-1000.json" --native "$tmp/native/detail-native-1000.json" --rows "$tmp/rows.json" --out "$tmp/summary.json"
python "$dir/wide_expand.py" grade @common --primary "$tmp/rows.json" --extra "$tmp/wide/extra-1000.json" --rows "$tmp/expanded-rows.json" --out "$tmp/expanded-summary.json"
```

Để tính lại từ văn bản, dùng `wide_encode.py` với ONNX Runtime CPU, NumPy và Tokenizers, rồi chạy `wide_search.py` để lập hai danh sách. Bản mã hóa kiểm tra mã băm của mô hình, bộ tách từ và tệp trọng số. Tệp safetensors là bản chuyển định dạng từ trọng số BGE-M3 đã khóa. Đối chiếu cục bộ xác nhận 391 tensor trùng từng byte. Chạy `wide_expand.py collect` để chấm lại các cặp mới và `wide_latency.py` để đo thời gian. Mỗi lệnh có hướng dẫn tham số qua `--help`. [Mã dựng và chạy bộ mã hóa](wide_encode.py) · [Nguồn trọng số của BAAI](https://huggingface.co/BAAI/bge-m3/commit/9a0624b896d81da7492a910ffa53731274b6cf3d)
