# Tìm lại nguồn bằng một chi tiết còn nhớ

**Trên 29 câu mà bộ ghép app–QLVB từng bỏ sót, thêm tên website tìm lại được 10 câu.** Cả 911 câu đã đúng vẫn có nguồn trong năm mục đầu. Kết quả tăng từ **911 lên 921/940 (98,0%)**. Trên chính 29 câu này, nút mới của app dùng bộ tìm kiếm cục bộ tìm thêm **5 câu**. Đây là hai phép đo với hai danh sách ứng viên khác nhau. [Kết quả và mã từng câu](detail-summary-1000.json)

## Nút mới hoạt động thế nào?

Sau khi tìm bằng từ khóa, người dùng có thể bấm **Tìm nguồn khác** dù trang đầu đã có kết quả hay đang trống. Người dùng có thể để trống ô **Chi tiết còn nhớ**, nhập tên website hoặc một cụm từ. Nút **Tìm nguồn** mở tối đa năm mục. Người dùng có thể sửa hoặc xóa chi tiết và quay về kết quả ban đầu. Bộ lọc nhóm đang chọn đi theo lượt tìm. [Màn hình tìm kiếm](../../../apps/web/src/SearchScreen.tsx)

App tiếp tục dùng câu hỏi ban đầu để tìm ứng viên. Khi có chi tiết, app xét thêm các ghi chú phù hợp trong thư viện người dùng được phép xem. Với tên website, app đối chiếu địa chỉ nguồn đã lưu hoặc tiêu đề dạng địa chỉ. Với cụm từ, app ưu tiên cả cụm xuất hiện trong cùng một trường hoặc đoạn trích. Trong năm mục, app dành một chỗ cho mục đứng đầu trước khi thêm chi tiết. Ở chế độ tìm mặc định, danh sách đem đối chiếu (tối đa năm mục đầu) giữ nguyên mã ghi chú và thứ tự ở cả 1.000 câu. [Cách chọn và xếp ghi chú](../../../apps/backend/search/detail_ranking.py)

## Tìm thêm được bao nhiêu?

Trong 1.000 câu có 940 câu còn ghi chú gốc trong kho và 60 câu đã rút ghi chú đó. Một câu đạt khi đúng ghi chú xuất hiện ở một trong năm mục đầu. Cột cuối so cùng từng câu với lượt bỏ trống chi tiết của chính bộ tìm kiếm ở bảng đó. [Nguồn câu hỏi và quy tắc chấm](../public-1000/README.md)

| Bộ ghép app–QLVB, dùng đúng danh sách của phép thử 911 | Đúng ngay mục đầu / 940 | Đúng trong năm mục / 940 | Tìm thêm / mất đi |
| --- | ---: | ---: | ---: |
| Bỏ trống chi tiết | 870 | 911 | — |
| Điền website tìm được từ câu hỏi đã công bố | 881 | **921** | **+10 / 0** |
| Điền một website khác có thật trong bộ thử | 409 | 886 | 0 / −25 |
| Nhấn lại một cụm nguyên văn đã có trong câu hỏi | 759 | 910 | +3 / −4 |

Trong **29 câu trượt**, có **25 câu WebFAQ** xác định được website và **4 câu Đồng Nai** không có manh mối theo cách này. Tên website giúp tìm đúng **10/25** câu có manh mối, tức **10/29** trên toàn nhóm. Chín ghi chú tìm lại đã nằm trong 25 vị trí đầu của app hoặc QLVB. Một ghi chú đến từ lượt tìm thêm theo website. Ở 15 câu WebFAQ còn trượt, ghi chú đúng đều có trong tập ứng viên nhưng vẫn nằm ngoài năm mục hiển thị. Chẳng hạn, với câu hỏi về lợi ích học IELTS từ cấp 2, cấp 3, chi tiết `wiseenglish.edu.vn` đưa ghi chú gốc vào vị trí thứ ba. [Dữ liệu tính lại](detail-replay.zip) · [Trang nguồn trong bộ WebFAQ](https://wiseenglish.edu.vn/khoa-hoc/ielts-for-teens)

| Nút mới trong app, gọi qua API có đăng nhập | Đúng ngay mục đầu / 940 | Đúng trong năm mục / 940 | Tìm thêm / mất đi |
| --- | ---: | ---: | ---: |
| Bỏ trống chi tiết | 739 | 748 | — |
| Điền website tìm được từ câu hỏi đã công bố | 760 | **816** | **+68 / 0** |
| Điền một website khác có thật trong bộ thử | 370 | 743 | 0 / −5 |
| Nhấn lại một cụm nguyên văn đã có trong câu hỏi | 700 | 793 | +46 / −1 |

Trong 68 câu app tìm thêm trên toàn bộ phép thử, **5 câu** thuộc đúng nhóm 29 đã nêu. Nút này lấy ứng viên từ hai cách tra PostgreSQL của app rồi xếp bằng BGE cục bộ khi có ứng viên để chấm. Trong lượt bỏ trống, 902/1.000 trang dùng BGE. Mốc 921 dùng thêm thứ hạng ngữ nghĩa của QLVB đã ghi ở nghiên cứu trước. [Luồng tìm nguồn trong app](../../../apps/backend/search/related_sources.py) · [Mốc ghép để so sánh](HOI_Y_TIM_NGUON.md)

Với **19 câu có đáp án “Không”**, thêm website giúp app đi từ **13 lên 15/19**, còn bộ ghép cùng đạt **18/19** ở cả hai lượt. Với **35 câu có đáp án “Có”**, app đi từ **26 lên 29/35** và bộ ghép từ **34 lên 35/35**. Ở **60 câu đã rút nguồn**, số câu vẫn hiện gợi ý giữ ở **53/60** đối với nút trong app và **60/60** đối với bộ ghép. Cả 60 câu này thuộc MLQA và không có chi tiết website để bổ sung. [Số liệu theo nhóm](detail-summary-1000.json)

## Chi tiết website lấy từ đâu?

Bộ thử không lưu lượt tra cứu mà người dùng thật tự gõ thêm chi tiết. Để thử có đối chứng trên dữ liệu hiện có, chương trình tạo một bản chỉ chứa câu hỏi nguyên văn và mã ngẫu nhiên. Với mỗi câu, nó tra toàn bộ **1.173.796 dòng** trong bản WebFAQ tiếng Việt đã khóa phiên bản. Chỉ khi mọi dòng khớp nguyên văn đều cho cùng một tên miền hợp lệ mới lấy tên miền đó. Chương trình đọc trường câu hỏi và hostname, bỏ qua nội dung câu trả lời cũng như đường dẫn đến bài cụ thể. Khóa cách tạo manh mối và xếp hạng trước khi chấm kết quả. [Quy tắc đã khóa](detail-protocol.json) · [Bản dữ liệu WebFAQ](https://huggingface.co/datasets/PaDaS-Lab/webfaq/tree/692dd5d911a9f0172215e82e5fa1fb1fc2cc9c6e/data)

- **536 câu có một website duy nhất**, gồm 534 câu WebFAQ và hai câu Đồng Nai xuất hiện lại ở website khác. Khi kiểm tra sau khi chấm, cả 534 website WebFAQ đều trùng nơi đăng thực tế. Trong 536 câu có 519 tên miền chưa xuất hiện nguyên văn trong câu hỏi. Cả 10 câu tìm thêm của bộ ghép đều thuộc 519 câu này.
- **464 câu giữ trống chi tiết**, gồm 458 câu không khớp và sáu câu khớp nhiều website. Phép thử điền chi tiết cho tất cả câu đủ điều kiện, gồm cả các câu đã tìm đúng từ đầu.
- Đối chứng nhớ nhầm chọn một tên miền khác trong 62 website được xác định ở bộ thử. Đối chứng cụm từ lấy nguyên đoạn có sẵn trong câu hỏi. Hai đối chứng này giúp phân biệt tác dụng của thông tin mới và tác dụng của việc nhấn mạnh thông tin đã có. [Manh mối và vị trí cụm từ của từng câu](detail-cues-1000.json)

Kết quả 10/29 cho biết điều gì xảy ra **nếu người dùng nhớ đúng website** trên bộ câu hỏi đã dùng trước đây. Tỷ lệ người dùng thực sự nhớ website, thời gian họ nhận ra ghi chú đúng và khả năng một tên cơ quan hay địa điểm giúp ích đến mức tương tự vẫn cần đo từ lượt sử dụng thực tế.

## Chờ bao lâu khi bấm tìm?

Trên máy thử dùng CPU, lần gọi API của nút mới khi bỏ trống chi tiết có trung vị **6,36 giây** trên 1.000 câu và mốc 95% **8,38 giây**. Trong lượt chấm nhiều phương án cho cùng một câu hỏi, chương trình tận dụng lại các điểm BGE có đầu vào giống hệt nhau. Vì thế, nhóm đã đo riêng 24 câu có website, lần này chấm lại mô hình ở từng lần bấm và luân phiên thứ tự hai lượt. Mô hình đã nạp sẵn. [Thời gian từng cặp](detail-wait-24.json)

| 24 câu đo thêm qua API thật | Trung vị | Mốc 95% |
| --- | ---: | ---: |
| Bỏ trống chi tiết | 5,46 giây | 8,81 giây |
| Điền tên website | 5,72 giây | 8,73 giây |

## Kiểm tra lại

Trong Chrome, 15 kiểm tra với app thật và PostgreSQL đã xác nhận thao tác tìm có hoặc thiếu chi tiết, giữ bộ lọc, quay lại trang đầu và giới hạn năm mục. Toàn bộ 340 kiểm thử web, 104 kiểm thử tìm kiếm phía máy chủ và bản dựng web đều đã chạy thành công. Thử nghiệm dùng dữ liệu công khai và kho QA riêng. Các lượt chạy BGE dùng CPU cục bộ, chi phí gọi API mô hình bên ngoài là **0 USD/lượt**.

Để chấm lại từ các lần chạy đã lưu, dựng bộ câu hỏi theo hướng dẫn của bộ 1.000, đặt đường dẫn vào `$corpus`, rồi chạy từ thư mục gốc repo với Python có NumPy. Gói mới chứa danh sách ứng viên, các trang app đã trả về và kết quả của từng câu. [Bộ 1.000](../public-1000/README.md) · [Gói kết quả](detail-replay.zip)

```powershell
$dir = 'evals/vietnamese-journeys/public-fusion'
$saved = 'tmp/detail-replay'
Expand-Archive "$dir/replay-inputs.zip" "$saved/base" -Force
Expand-Archive "$dir/expert-replay.zip" "$saved/previous" -Force
Expand-Archive "$dir/detail-replay.zip" "$saved/detail" -Force
python "$dir/score_remembered_detail.py" --corpus $corpus --signals "$saved/base/signals-1000.json" --prior "$saved/previous/expert-rows-1000.json" --cues "$dir/detail-cues-1000.json" --pools "$saved/detail/detail-pools-1000.json" --native "$saved/detail/detail-native-1000.json" --app 'evals/vietnamese-journeys/public-1000/positions.jsonl' --out "$saved/detail-summary-1000.json" --positions "$saved/detail-positions-1000.json"
```

Để dựng lại manh mối từ bản WebFAQ gốc, chạy `detail_projection.py` với `--offset-receipt detail-cue-receipt.json`, rồi dùng `detail_cues.py` và `detail_cue_manifest.py`. Để gọi lại API với dữ liệu thử, chuẩn bị cơ sở PostgreSQL riêng `kt_eval_edge_pairs` và mô hình BGE đã khóa. Trong cửa sổ đã cấu hình môi trường đó, chạy các lệnh dưới đây. Cơ sở sẽ quay về trạng thái ban đầu khi mỗi phép đo kết thúc. [Hướng dẫn chuẩn bị môi trường](../quote-evidence/LOCAL_SETUP.md)

```powershell
$env:DJANGO_SETTINGS_MODULE = 'config.settings'
$env:KT_EVAL_ALLOW_DISPOSABLE = '1'
$env:DJANGO_ALLOWED_HOSTS = 'localhost,127.0.0.1'
$env:SEARCH_MEMORY_CANDIDATES = '0'
$env:SEARCH_QUOTE_EVIDENCE_ENABLED = '0'
python "$dir/detail_api_replay.py" candidates --corpus $corpus --cues "$dir/detail-cues-1000.json" --out "$saved/new-pools.json"
python "$dir/detail_api_replay.py" api --corpus $corpus --cues "$dir/detail-cues-1000.json" --out "$saved/new-native.json"
python "$dir/measure_detail_click.py" --corpus $corpus --cues "$dir/detail-cues-1000.json" --native "$saved/new-native.json" --out "$saved/new-wait.json"
```
