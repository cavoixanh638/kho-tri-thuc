# Tìm nguồn khác khi ứng dụng không có Internet

**Bấm một lần, giữ nguyên câu hỏi, tìm đúng ghi chú trong năm gợi ý ở 920/940 câu (97,87%).** Kết quả bằng [mốc nghiên cứu ngày 03/12](TIM_LAI_29.md). Trong số đó có 392 câu đã tìm được ở trang mặc định và 528 câu tìm thêm nhờ nút **Tìm nguồn khác**. Còn 20 câu có nguồn mà cả hai cách đều bỏ sót.

Một câu được tính là tìm thấy khi danh sách chứa đúng mã ghi chú gốc. Người dùng cần mở ghi chú để đọc câu trả lời. Bài kiểm tra đo khả năng tìm nguồn. Tỷ lệ này không cho biết app có thể tự viết câu trả lời chính xác đến mức nào.

## Người dùng sẽ thấy gì?

Tìm như thường lệ. Nếu chưa thấy ghi chú cần đọc, bấm **Tìm nguồn khác** ngay cả khi trang ban đầu đã có kết quả. App tìm sâu trên máy, dùng cả nội dung ghi chú lẫn địa chỉ nguồn đã lưu. Người dùng có thể chọn **Thêm chi tiết** khi nhớ thêm điều gì đó hoặc **Về kết quả ban đầu**. Toàn bộ 1.000 câu trong phép đo này đều dùng nguyên câu hỏi gốc.

| Cách tìm | Đúng ngay mục đầu | Trong ba mục đầu | Trong năm mục đầu |
| --- | ---: | ---: | ---: |
| Mặc định | 378/940 | 389/940 | 392/940 |
| Bản nghiên cứu | 871/940 | 907/940 | 920/940 |
| Nút Tìm nguồn khác khi bị chặn mạng | **872/940** | **906/940** | **920/940** |

- **Tìm mặc định giữ nguyên ở 1.000/1.000 lượt.** Thứ tự, điểm, đoạn trích, cách xếp hạng, dạng khớp, trạng thái mở rộng và vị trí phân trang đều khớp bản cũ. Nút chạy tìm sâu ở đủ 1.000 lượt. Cả 5.000 lượt mở đều trả đúng ghi chú còn hoạt động.
- **19 câu có đáp án “Không”** đều có ghi chú gốc trong năm mục. Có 16 câu đúng ngay mục đầu, 18 câu đúng trong ba mục. Câu hỏi về việc lưu bản giấy tờ ở cơ quan công an chuyển từ hạng 3 xuống hạng 4.
- **60 câu đã rút tài liệu gốc** được chấm riêng. Tìm mặc định vẫn đưa gợi ý ở 9/60 lượt. Tìm sâu đưa gợi ý ở 60/60 lượt. Vì vậy, thấy một gợi ý không có nghĩa là kho có câu trả lời. Trang kết quả nhắc người dùng mở ghi chú và kiểm tra nội dung.

| Nguồn có trong kho | Số câu | Mặc định tìm thấy | Tìm sâu tìm thấy |
| --- | ---: | ---: | ---: |
| WebFAQ | 540 | 218 | 523 |
| MLQA | 240 | 123 | 240 |
| Belebele | 130 | 34 | 130 |
| Đề án 06 | 30 | 17 | 27 |

## Hai câu thay đổi kết quả so với bản nghiên cứu

Cả hai phiên bản cùng tìm thấy 919 câu. Mỗi phiên bản tìm được thêm một câu khác nhau. Trên toàn bộ 1.000 câu, có 873 danh sách trùng cả năm vị trí. Khi chạy lại riêng hai câu dưới đây, app lặp lại đúng cả hai danh sách của lượt đo chính.

| Nội dung tra cứu | Trong bản nghiên cứu | Khi bấm nút | Mã câu trong bộ thử |
| --- | --- | --- | --- |
| Điểm du lịch gần khách sạn Treebo Tryst Royce | Ngoài năm mục | Hạng 4 | `webfaq-aab17c3b7deffc6a402dd97d250a8cb0` |
| Dịch vụ sửa ron tủ lạnh tại Nhà Bè | Hạng 5 | Ngoài năm mục | `webfaq-e13dc644412da2afaa7bba7a3f1bde72` |

Với từng câu, hai phiên bản chấm cùng tập ghi chú và giữ nguyên ba vị trí đầu. Bản nghiên cứu nhóm các cặp câu hỏi và ghi chú có độ dài gần nhau từ nhiều lượt tra cứu. App xử lý riêng từng câu hỏi. Khi giữ nguyên mô hình BGE và đúng cặp văn bản cần chấm, chỉ thay các cặp đi cùng, phép thử tái hiện được cả hai mức điểm. Điểm của ghi chú về khách sạn tăng từ −7,800206 lên −7,008521. Điểm của ghi chú về ron tủ lạnh giảm từ −5,143482 xuống −5,540366. Khi thay riêng điểm BGE của các ứng viên bằng điểm cũ để đối chiếu, thứ tự năm mục trở lại như bản nghiên cứu ở cả hai câu. Kết quả công bố dùng điểm app tự tính.

## Phải chờ bao lâu?

| Thao tác | Số lượt | Trung vị | 95% số lượt hoàn thành trong khoảng |
| --- | ---: | ---: | ---: |
| Tìm mặc định | 1.000 | 0,98 giây | 1,60 giây |
| Bấm Tìm nguồn khác | 1.000 | 5,77 giây | 11,69 giây |
| Mở một ghi chú | 5.000 | 7,13 mili giây | 9,34 mili giây |

Lượt bấm đầu khi BGE-M3 chưa được nạp vào bộ nhớ mất **29,66 giây**. Thời gian đo ở API, tách riêng từng thao tác, chưa tính thời gian hiển thị trên trình duyệt hoặc thời gian đọc. Mỗi lượt tìm tốn **0 đồng phí API**. App không gọi Google, QLVB bên ngoài hay dịch vụ mô hình trực tuyến.

[Tổng hợp và mã các câu đổi hạng](offline-button-summary-1000.json) · [Dữ liệu để chấm lại](offline-button-1000.json.gz) · [Bộ kiểm thử](offline_button.py) · [Cách ly mạng trên Windows](offline_button_lowbox.py)

## Cách kiểm tra

Lần đo ngày 12/12/2026 dùng [mã ứng dụng b04903b](https://github.com/cavoixanh638/kho-tri-thuc/commit/b04903b5a192b753edd61e0588d9438790adb81e). Bộ thử có 540 câu WebFAQ, 300 câu MLQA, 130 câu Belebele và 30 câu Đề án 06. Trong 940 ghi chú, 658 mục xác định được duy nhất địa chỉ trang gốc từ văn bản đã lưu. 282 mục còn lại chỉ dùng nội dung có sẵn. Ứng dụng không truy cập các trang web này khi tìm.

1. Tạo PostgreSQL tạm trên máy và nạp 940 ghi chú. Tiến trình tìm kiếm chỉ nhận dữ liệu thư viện, địa chỉ nguồn đã xác định, câu hỏi và bộ lọc. Chương trình chấm điểm giữ riêng đáp án và thứ tự của các lần thử trước.
2. Chạy ứng dụng trong Windows AppContainer không có quyền mạng. Cả hai phép thử kết nối trực tiếp tới máy chủ qua IPv4 và IPv6 đều bị chặn. Tiến trình chỉ được cấp một kênh tới PostgreSQL thử trên máy. Máy tính vẫn có mạng cho các ứng dụng khác.
3. Đăng nhập và gọi tuyến tìm mặc định với giới hạn 25 mục. Dùng đúng câu hỏi đó để gọi chức năng **Tìm nguồn khác** với `other_sources=true` và `limit=5`. Mở từng gợi ý qua API chi tiết, đối chiếu mã và kiểm tra ghi chú còn tồn tại. Các yêu cầu đi qua Django, bao gồm kiểm tra phiên đăng nhập, truy vấn PostgreSQL và chạy mô hình cục bộ.
4. Đối chiếu theo mã câu hỏi với [kết quả mặc định](../public-1000/positions.jsonl) và [bản nghiên cứu](TIM_LAI_29.md). Các bản ghi cũ chỉ dùng khi chấm. Thử riêng trên Chrome để kiểm tra mỗi lần bấm gửi một yêu cầu, mở được ghi chú, có thể thêm chi tiết và trở lại kết quả ban đầu.

Máy đo dùng Intel Core i5-12400, Python 3.13.15, PostgreSQL 18.4, Django 5.2.19 và ONNX Runtime 1.32.0. BGE-M3 và bộ xếp hạng BGE đã có trên máy. Chỉ mục ghi chú đã được tạo trước. Tốc độ có thể thay đổi khi chưa có chỉ mục, đổi máy hoặc đổi kích thước kho. Kết quả chỉ áp dụng cho bộ câu hỏi công khai này.

## Chấm lại hoặc chạy lại

Từ thư mục gốc của repo, [dựng bộ câu hỏi](../public-1000/README.md#dựng-lại-bộ-câu-hỏi) một lần. Giữ lại `tmp/public-1000/corpus.json` và thư mục `tmp/public-1000/input`. Có thể chép bộ đã dựng từ máy khác. Mã SHA-256 của `corpus.json` là `55e801155d4da1c525283921560ba8d85237259a58c78ad3b98245353ec042ec`.

**Chấm lại các danh sách đã lưu** chỉ cần Python 3.11 trở lên và tệp `corpus.json`. Bước này đối chiếu lại từng mã ghi chú và tính thời gian từ số liệu đã ghi.

```powershell
$dir = "evals/vietnamese-journeys/public-fusion"
python "$dir/offline_button_results.py" --corpus tmp/public-1000/corpus.json --pages "$dir/offline-button-1000.json.gz"
```

**Chạy lại ứng dụng khi bị chặn mạng** cần môi trường Python của app trên Windows, PostgreSQL và [hai mô hình đã chuẩn bị sẵn](../../../docs/operations/LOCAL_SETUP.md#nút-tìm-nguồn-khác). Chọn thư mục tạm trên ổ đĩa cục bộ còn đủ chỗ cho bản sao môi trường Python, mô hình, chỉ mục và cơ sở dữ liệu tạm.

```powershell
$py = "$env:LOCALAPPDATA/KhoTriThuc/venv/Scripts/python.exe"
$dir = "evals/vietnamese-journeys/public-fusion"
& $py -B -u "$dir/offline_button.py" `
  --corpus tmp/public-1000/corpus.json --raw-dir tmp/public-1000/input `
  --default-baseline evals/vietnamese-journeys/public-1000/positions.jsonl `
  --deep-baseline "$dir/context-replay.zip" `
  --pg-bin "C:/Program Files/PostgreSQL/18/bin" `
  --stage-dir $env:TEMP --out tmp/public-1000/offline-live.json
```

Nếu gián đoạn, chạy lại cùng lệnh trên cùng phiên bản để tiếp tục từ câu đã lưu gần nhất. Chọn tên tệp đầu ra khác nếu muốn chạy mới từ đầu. Dữ liệu công khai cho phép so sánh năm vị trí đầu của cách tìm mặc định. Lần đo gốc còn lưu toàn bộ trang để so sánh điểm, đoạn trích và phân trang.

[Danh sách kết quả đã lược bỏ nội dung](offline-button-1000.json.gz) chỉ giữ mã công khai, thời gian, kết quả đối chiếu và mã băm. Tệp gốc gồm cả các đoạn trích và mã nội bộ được giữ ngoài repo. Để tắt tìm sâu, đặt `SEARCH_DEEP_MODEL_DIR` thành chuỗi rỗng và khởi động lại app. Nút sẽ dùng cách tìm dự phòng trên máy.
