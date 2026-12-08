# Google Drive tìm thêm được bao nhiêu trong 20 ghi chú app bỏ sót?

Ngày 04/12/2026, đã chạy đủ 1.000 câu hỏi tiếng Việt trên cùng 940 ghi chú trong một thư mục Google Drive riêng tư. Khi nhận nguyên câu hỏi, Drive tìm thêm **0/20**. Khi chương trình tự chọn một từ khóa trong câu hỏi, Drive tìm thêm **1/20**. Phép thử dùng ô tìm kiếm tệp trên web của Google Drive. Chi phí API phát sinh là **0 đồng** và không cần liên kết Cloud Billing. [Hướng dẫn tìm tệp của Google](https://support.google.com/drive/answer/2375114?hl=vi)

Ngày 08/12/2026, khi giới hạn cả hai cách ở **năm gợi ý**, bản thử tìm sâu của app đạt **920/940**. Dành vị trí cuối cho Drive tìm theo từ khóa đạt **917/940**. Cách ghép này tìm thêm một câu và làm mất bốn câu từng đúng. [So sánh theo từng câu](google-drive-fixed-five-1000.json)

## Người dùng tìm thấy gì?

Trong 1.000 câu, có 940 câu còn ghi chú làm căn cứ và 60 câu đã chủ động rút ghi chú đó khỏi kho. Ba cột giữa đếm số câu tìm thấy đúng **ghi chú gốc** ở từng vị trí. Cột cuối đếm số lần hệ thống vẫn gợi ý khi thiếu nguồn. [Nguồn và cách chọn câu](../public-1000/README.md)

| Cách tìm | Đúng ở vị trí đầu / 940 | Đúng trong ba mục / 940 | Đúng trong năm mục / 940 | Vẫn gợi ý khi thiếu nguồn / 60 |
|---|---:|---:|---:|---:|
| Tìm mặc định của app | 378 | 389 | 392 | 9 |
| Bản thử tìm sâu của app, dùng tiêu đề và nội dung | 871 | 907 | 916 | 60 |
| Bản thử tìm sâu của app, có thêm đường dẫn trang nguồn | 871 | 907 | **920** | 60 |
| Google Drive nhận nguyên câu hỏi | 31 | 31 | **31** | **0** |
| Google Drive nhận một từ khóa tự chọn từ câu hỏi | 481 | 611 | **631** | 60 |

Mốc **920/940** là kết quả khi mở đủ năm gợi ý của bản thử tìm sâu. Mốc **916/940** dùng đúng hai trường mà Google nhận. Lượt tìm mặc định của app dừng sớm hơn khi chưa đủ căn cứ. [Phép đo mặc định](../public-1000/KET_QUA.md) · [Phép đo tìm sâu](TIM_LAI_29.md)

Với nguyên câu hỏi, Drive trả danh sách ở **40/1.000** lượt. Khi đúng, ghi chú đều đứng đầu. Dùng một từ khóa nâng số lượt có danh sách lên **999/1.000**, gồm cả **60/60** câu đã rút nguồn. Riêng **19 câu có đáp án “Không”** đều có ghi chú trong kho. Trong năm kết quả đầu, bản thử tìm sâu thấy đủ **19/19**, Drive thấy **2/19** khi nhận cả câu và **12/19** khi nhận từ khóa.

## 20 câu còn trượt

| So với 920 câu bản thử của app đã tìm đúng | Cả hai cùng đúng | Drive tìm thêm | Drive bỏ sót câu app đã đúng | Cả hai cùng trượt |
|---|---:|---:|---:|---:|
| Drive nhận cả câu | 31 | 0 | 889 | 20 |
| Drive nhận một từ khóa | 630 | **1** | 290 | 19 |

Ca tìm thêm là câu hỏi về việc dán phim cách nhiệt cho xe SUV mới (`q-0293`). Khi nhận cả câu, Drive trả danh sách trống. Với từ **SUV**, Drive trả hai ghi chú và xếp đúng ghi chú ở vị trí đầu. Ở **19 câu còn lại**, từ khóa chương trình chọn không xuất hiện nguyên từ trong tiêu đề hoặc nội dung của ghi chú đúng. Chọn một từ hiếm trong toàn kho vì thế có thể hướng người dùng sang một ghi chú khác.

So với mốc tìm toàn kho **911/940** ngày 02/12, Drive nhận nguyên câu tìm thêm **0/29**, còn Drive nhận từ khóa tìm thêm **1/29**. So với mốc chỉ dùng tiêu đề và nội dung đạt **916/940**, hai con số là **0/24** và **1/24**. Cả hai lần tìm thêm đều là câu về xe SUV. [Mốc tìm toàn kho](TIM_TREN_TOAN_KHO.md) · [Bản chỉ dùng văn bản](TIM_LAI_29.md)

Để đo lợi ích nếu giữ năm gợi ý của app, sau khi chạy xong đã thử nối vào cuối danh sách **một** ghi chú của Drive. Quy tắc luôn lấy mục đầu tiên chưa có trong năm mục của app. Trên 1.000 câu, có thể thêm một mục ở **620** câu, gồm **55/60** câu đã rút nguồn. Cách này tăng từ **920 lên 921/940** và giữ đủ 920 câu cũ, nhưng người dùng có thể phải xem tới **sáu** mục. Với mức tăng **0,11 điểm phần trăm** trên bộ này, kết quả ủng hộ việc giữ quy trình tìm hiện tại. Đây là phép ghép lại hai danh sách đã thu, chưa có lượt dùng thử với người thật.

## Nếu người dùng chỉ xem năm gợi ý

Giữ bốn mục đầu của bản thử tìm sâu. Ở vị trí thứ năm, lấy mục đầu tiên của Drive chưa có trong bốn mục đó. Nếu Drive trả danh sách trống hoặc chỉ lặp lại bốn mục đầu, dùng lại mục thứ năm của app. Quy tắc được ghi trước khi chấm cách ghép này. Kết quả tìm riêng của Drive và phép thêm mục thứ sáu đã được biết từ ngày 04/12. Cả hai lượt dưới đây dùng lại kết quả đã lưu của đủ 1.000 câu, với chi phí API phát sinh **0 đồng**. [Quy tắc đã chốt](https://github.com/cavoixanh638/kho-tri-thuc/blob/2d6403895b029c5f5d7918dd7f3002f0cb715810/evals/vietnamese-journeys/public-fusion/google-drive-protocol.json)

| Cách chọn mục thứ năm | Câu đổi gợi ý cuối / 1.000 | Đúng trong năm mục / 940 | Tìm thêm trong 20 câu trượt | Mất trong 920 câu từng đúng |
|---|---:|---:|---:|---:|
| Dùng thứ tự của app | 0 | **920** | 0 | 0 |
| Dùng Drive tìm bằng nguyên câu | 8 | **920** | 0 | 0 |
| Dùng Drive tìm bằng từ khóa | 598 | **917** | 1 | 4 |

Bốn ghi chú bị đẩy khỏi vị trí thứ năm trả lời các câu về sửa ron tủ lạnh ở Nhà Bè, lợi ích của việc học IELTS từ cấp 2 hoặc cấp 3, chọn phim cách nhiệt ở Bạc Liêu và xử lý khi thiếu điểm IELTS để du học Singapore. Câu tìm thêm vẫn là câu về xe SUV. Cả ba cách đều tìm đúng nguồn trong ba mục đầu ở **19/19 câu có đáp án “Không”**. Khi nguồn đã bị rút, cả ba vẫn hiện gợi ý ở **60/60** câu. [Mã các câu tìm thêm và bỏ sót](google-drive-fixed-five-1000.json)

Gộp tất cả các mục mà bản thử của app và cả hai cách tìm Drive đã trả về cho từng câu, ghi chú đúng xuất hiện ở **921/940 câu**. Với **19 câu còn lại**, ghi chú đúng vắng trong cả ba danh sách. Muốn vượt 921 trên bộ này, bước tìm kiếm phải đưa thêm ghi chú đúng vào danh sách ứng viên. [Đếm trên hợp ba danh sách](google-drive-fixed-five-1000.json)

## Cách đo và thời gian chờ

Mỗi ghi chú là một tệp văn bản UTF-8 chứa tiêu đề, một dấu xuống dòng và nguyên văn nội dung. Tên tệp là mã ẩn danh. Đã kiểm tra đủ **940/940** tệp có thể tìm được từ nội dung. Với 23 tệp cuối, lượt kiểm kết hợp một từ trong nội dung với tên tệp. Ở phép đối chứng âm, Drive trả danh sách trống khi ghép tên tệp với một từ không có trong nội dung. [Giao thức kiểm thử](google-drive-protocol.json)

Ở cả hai lượt, người dùng chỉ cần nhập câu hỏi gốc. Lượt thứ nhất gửi nguyên câu. Lượt thứ hai đếm số ghi chú chứa từng từ trong câu rồi chọn từ xuất hiện trong ít ghi chú nhất và có mặt trong kho. Nếu bằng nhau thì lấy từ xuất hiện trước trong câu hỏi. Các câu dùng cùng một từ được chấm bằng cùng danh sách của Drive. Chương trình chỉ dùng câu hỏi, tiêu đề và nội dung để chọn từ. Đáp án nằm trên máy để đối chiếu sau khi thu kết quả. Drive tìm trong cùng một thư mục và xếp các tệp theo **mức độ liên quan**. [Mã chọn từ](drive_query_terms.py) · [Tìm trong một thư mục](https://workspaceupdates.googleblog.com/2018/01/search-within-folder-in-google-drive.html)

| Truy vấn gửi tới Drive | Số mẫu thời gian | Trung vị | 95% lượt xong trong |
|---|---:|---:|---:|
| Nguyên câu hỏi | 1.000 câu | 1,45 giây | 4,46 giây |
| Từ khóa | 805 truy vấn khác nhau | 1,16 giây | 1,66 giây |

Thời gian tính từ thao tác nhập hoặc mở truy vấn đến lúc đọc được danh sách hoặc thông báo trống trên trình duyệt. Nhiều tab chạy song song. Thời gian này bao gồm thao tác trình duyệt và mạng. Các chỉ số chất lượng phản ánh việc tìm lại đúng ghi chú tham chiếu trong bộ dữ liệu công khai. Phép thử Google Cloud Agent Search được ghi riêng. [Đối chứng Google Cloud](DOI_CHIEU_GOOGLE.md)

## Chấm lại từ các kết quả đã lưu

Gói dữ liệu gồm `original.ndjson`, `rarest-term.ndjson` và `index-controls.ndjson`. Hai tệp đầu chứa mã câu, các mã ghi chú theo đúng thứ tự Drive hiển thị và thời gian đã đo. Tệp cuối lưu một mã tệp đã tìm thấy cho từng đối chứng nội dung. [Tải dữ liệu đã ẩn danh](google-drive-replay.zip) · [Mã chấm](score_google_drive.py)

Dựng `corpus.json` theo hướng dẫn của bộ 1.000 câu. Chạy từ thư mục gốc repo, đặt `$corpus` thành đường dẫn đến tệp đã dựng. Các lệnh này dùng dữ liệu đã lưu và chạy hoàn toàn trên máy. [Hướng dẫn dựng dữ liệu](../public-1000/README.md)

```powershell
$dir = 'evals/vietnamese-journeys/public-fusion'
$saved = 'tmp/google-drive-replay'
$bundle = "$saved/bundle"
Expand-Archive -LiteralPath "$dir/google-drive-replay.zip" -DestinationPath $saved -Force
python "$dir/google_reference.py" export --corpus $corpus --bundle $bundle
python "$dir/score_google_drive.py" --mode original --bundle $bundle --index-controls "$saved/index-controls.ndjson" --results "$saved/original.ndjson" --out "$saved/score-original.json"
python "$dir/score_google_drive.py" --mode rarest-term --bundle $bundle --index-controls "$saved/index-controls.ndjson" --results "$saved/rarest-term.ndjson" --out "$saved/score-term.json"
```

Trong mỗi tệp kết quả, `offline_fixed_five` chứa điểm khi chỉ hiển thị năm mục và mã các câu thay đổi từ đúng sang sai hoặc ngược lại. `paired_top5_vs_prior_911` đối chiếu riêng danh sách của Drive với mốc 911 ngày 02/12. `offline_extra_suggestion` trong kết quả từ khóa chứa phép thử cho xem tối đa sáu mục.
