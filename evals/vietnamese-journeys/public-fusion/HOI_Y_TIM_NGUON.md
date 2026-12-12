# Khi người dùng muốn tìm một nguồn khác

**Đề xuất cho người dùng bấm “Tìm nguồn khác” ngay cả khi app đã có kết quả.** Ở 19 câu, nút tìm tiếp trước đây bị ẩn trong khi danh sách ghép của app và QLVB có đúng nguồn. Mở được danh sách đó đưa số câu tìm đúng trong năm mục từ **892 lên 911 trên 940**. Đọc thêm tối đa hai ứng viên ngoài danh sách tốn thêm khoảng nửa giây mỗi lượt và vẫn đạt 911. Bốn chuyên gia AI đã góp ý về tìm kiếm, cách người dùng tra cứu, tiếng Việt và cách đo. Kết quả dưới đây lấy từ phép thử trên câu hỏi có nguồn công khai.

## Người dùng thấy gì sau một lần bấm?

Trong 1.000 câu có 940 câu còn tài liệu chứa đáp án trong kho và 60 câu đã rút tài liệu đó. Một câu được tính đúng khi danh sách hiển thị có ghi chú đối chiếu. Cột cuối đếm số câu người dùng vẫn nhận gợi ý dù nguồn đã bị rút. Bước tìm mặc định của app được giữ nguyên trong mọi phương án.

| Người dùng xem đến đâu | Đúng ngay mục đầu / 940 | Đúng trong ba mục / 940 | Đúng trong năm mục / 940 | Vẫn có gợi ý khi thiếu nguồn / 60 |
| --- | ---: | ---: | ---: | ---: |
| Trang kết quả sau bước kiểm tra đoạn trích, trước khi mở danh sách rộng hơn | 820 | 839 | 839 (89,3%) | 7 |
| Mở danh sách liên quan ở những trang quy trình trước cho phép | 849 | 889 | 892 (94,9%) | 60 |
| Thêm một ghi chú khớp từ vào danh sách của quy trình trước, nếu đủ điểm | 849 | 901 | 904 (96,2%) | 60 |
| Cho mở danh sách ghép app và QLVB ở mọi trang, BGE xếp thứ tự | **870** | **908** | **911 (96,9%)** | 60 |
| Cho ghi chú khớp từ tranh vị trí cuối trong danh sách ghép trên | 870 | 908 | 911 (96,9%) | 60 |
| Tìm sâu hơn, cho tối đa hai ghi chú ngoài tập ứng viên ban đầu tranh vị trí cuối | 870 | 908 | 911 (96,9%) | 60 |

Để so với từng hệ thống đứng riêng, ở cùng độ sâu năm mục trên bộ câu này, QLVB đạt **896/940**. App với nút **Tìm gần đúng** ở những nơi phiên bản hiện tại có nút đạt **714/940**. [Phép thử của hai hệ thống riêng lẻ](../public-1000/KET_QUA.md)

Ở cùng giới hạn năm mục, mở danh sách ghép trên mọi trang tìm thêm 19 câu và giữ được cả 892 câu đã đúng. Tám câu tăng thêm thuộc MLQA, sáu thuộc WebFAQ, năm thuộc bộ Đề án 06 Đồng Nai. Chẳng hạn, với câu số 49 về lệ phí đăng ký định danh điện tử, trang cũ đưa ra một mục và dừng. Người dùng có thể thấy ghi chú đối chiếu khi mở danh sách ghép. Khoảng ước lượng 95% cho mức tăng trên bộ này là **1,17–2,98 điểm phần trăm**, tính bằng cách lấy mẫu lại theo ghi chú gốc 10.000 lần. [Kết quả theo nguồn](expert-summary-1000.json) · [Câu 49 trong bộ hỏi đáp của Sở Công Thương Đồng Nai](https://sct.dongnai.gov.vn/vi/news/De-an-06/de-an-06-cua-chinh-phu-tuyen-truyen-va-pho-bien-phap-luat-50-cau-hoi-thuong-gap-ve-de-an-06-cua-thu-tuong-chinh-phu-6051.html)

Phương án thêm một ghi chú khớp từ dùng BM25 để chọn đoạn có từ đặc trưng của câu hỏi, rồi dùng BGE để kiểm tra. Trên danh sách cũ, cách này tìm thêm 12 nguồn, cả 12 đều điền vào chỗ còn trống. Trên danh sách ghép đủ năm, nó tìm thêm năm câu ở bộ phát triển (536 lên 541/568) nhưng chỉ thay đổi hai danh sách và tìm thêm **0 câu** ở bộ 1.000. [Bộ phát triển 604 câu](expert-summary-604.json) · [Quy tắc đã khóa trước khi chấm](expert-policy.json)

## Thử tìm sâu hơn để tranh vị trí thứ năm

Sau khi biết cách thêm một đoạn dừng ở 911 câu, nhóm thử một giả thuyết khác. Tập ban đầu gồm tám ứng viên của QLVB và ba của app sau khi bỏ trùng. Lần này cả hai ứng viên bổ sung đều phải nằm ngoài tập đó. Ứng viên thứ nhất là ghi chú khớp từ tốt nhất trong 25 vị trí đầu của một trong hai hệ thống. Ứng viên thứ hai là ghi chú còn lại khớp từ tốt nhất trong toàn kho. BGE đọc từng ghi chú được chọn, kể cả tiêu đề và mô tả, trong giới hạn 512 token.

Danh sách đủ năm giữ bốn mục đầu. Điểm BGE cộng điểm theo thứ hạng của ứng viên mới phải cao hơn mục thứ năm ít nhất 1,0 thì ứng viên đó mới được thay vào. Danh sách ngắn có thể thêm một mục ở cuối nếu điểm BGE đạt −2. Trên bộ phát triển, cách này tìm thêm **17** câu và giữ được toàn bộ **536** câu đã đúng, đạt **553/568**. Trong 17 câu tăng có 16 câu quy định giáo dục từ ViRHE và một câu thuộc bộ đánh giá địa điểm. Quy tắc đã được ghi vào Git trước khi chấm hai ứng viên mới trên bộ 1.000. [Mốc khóa cách xếp hạng](https://github.com/cavoixanh638/kho-tri-thuc/commit/8b6f8749aa544913062ebc4c04e6b9d34e9e8069) · [Kết quả bộ 604](deep-summary-604.json)

Trên bộ 1.000, BGE chấm thêm **1.996 cặp câu hỏi – ghi chú**. Có **106** danh sách thay đổi, trong đó có chín câu đã rút nguồn. Số câu tìm thêm và số câu mất nguồn đúng đều bằng **0**. Cả 29 câu còn trượt gồm 25 câu WebFAQ và bốn câu Đề án 06 Đồng Nai. ViRHE, nhóm tạo ra 16/17 câu tăng ở bộ phát triển, chỉ có trong bộ 604. [Đối chiếu từng câu và từng nguồn](deep-summary-1000.json)

| Nguồn đúng nằm ở đâu trong 29 câu còn trượt? | Số câu |
| --- | ---: |
| Nằm ngoài tập ban đầu, có trong 25 mục đầu của ít nhất một hệ thống, nhưng bước chọn theo từ khóa lấy ứng viên khác | 18 |
| Đã ở trong tập ứng viên ban đầu nhưng bị xếp sau mục thứ năm | 4 |
| Đã được chọn để BGE đọc thêm nhưng cuối cùng vẫn đứng ngoài trang kết quả | 3 |
| Nằm ngoài 25 mục đầu của cả hai hệ thống và bước tìm toàn kho cũng chọn mục khác | 4 |

Điểm nghẽn lớn nhất là chọn ghi chú nào để người dùng đọc trong số các ghi chú đã tìm được. Quy trình đáng thử tiếp là để người dùng chỉ ra **một chi tiết họ còn nhớ** sau khi đã xem năm mục, chẳng hạn tên cơ quan, tên địa điểm hoặc thư mục đã lưu. Chỉ đưa ra lựa chọn lấy từ dữ liệu có thật và cho phép bỏ qua. Sau đó đo số người xác nhận đúng nguồn, thời gian tìm và số lần dừng nhầm. Bộ câu hỏi hiện có không ghi lại người dùng còn nhớ chi tiết nào, nên mức tăng cho cách hỏi lại vẫn chưa được đo.

## Có đáng để người dùng đọc thêm?

Một phương án khác giữ nguyên trang đang đọc. Khi người dùng bấm tiếp, trang có kết quả hiện tối đa ba ghi chú chưa thấy. Trang trống dùng danh sách liên quan cũ. Nếu ai cũng bấm, hai màn hình cộng lại tìm đúng **911/940**. Trong 72 câu tăng so với màn hình đầu, có 27 câu xuất phát từ trang đã có kết quả và 45 câu từ trang trống. Người dùng có thể phải xem đến **tám ghi chú**. Ở 835 câu đã có đúng nguồn ngay trên trang đầu, bấm tiếp vẫn đưa thêm mục để đọc. Trên bộ phát triển, cách này đạt 540/568. Số liệu cho thấy nên để người dùng tự chọn mở rộng. Thời gian để họ nhận ra đúng nguồn cần được đo bằng thao tác thật. [Số mục đã hiện và số câu tìm đúng trên hai màn hình](expert-summary-1000.json)

Với **19 câu có đáp án “Không”**, trang trước khi mở rộng đưa đúng nguồn ở **16 câu**. Mở danh sách cũ hoặc danh sách ghép đều đạt **18/19**. Với **35 câu có đáp án “Có”**, các số tương ứng là **30/35** và **34/35**. Một nguồn đúng vẫn có thể khó đọc nếu đoạn hiển thị thiếu điều kiện hoặc ngoại lệ. Cách thử tiếp với người dùng là cho xem câu liền trước hoặc sau, tên nguồn và chủ đề có sẵn, rồi đo xem họ xác nhận đúng căn cứ trong bao lâu. [Đối chiếu các đoạn phủ định](DOAN_GOI_Y.md)

Nhóm thống kê đề xuất chỉ đưa một đoạn ra sớm khi điểm đoạn đó cách đủ xa ghi chú đứng thứ hai. Bộ phát triển có 63 câu cần xét, gồm 33 câu có nguồn và 30 câu đã rút nguồn. Kiểm chéo năm phần, giữ các câu chung ghi chú trong cùng phần, cho kết quả sau.

| Quy tắc đưa đoạn ra sớm | Gợi ý đúng | Gợi ý sai ở câu có nguồn | Gợi ý ở câu đã rút nguồn |
| --- | ---: | ---: | ---: |
| Ngưỡng đang dùng | 13 | 8 | 0 |
| Thử thêm khoảng cách với ghi chú thứ hai | 12 | 6 | 0 |

Trong lượt kiểm chéo, cách chọn theo khoảng cách bỏ được hai gợi ý sai nhưng làm mất một gợi ý đúng. Khi chọn lại trên cả bộ phát triển, ngưỡng cũ đứng đầu. Theo tiêu chí đã đặt trước, phép thử này dừng ở bộ 604. [Quy tắc và kết quả từng phần](expert-margin-604.json)

## Thời gian chờ

Trên 148 trang trước đây đã có kết quả và chưa cho tìm tiếp, lần đầu yêu cầu danh sách ghép **ước tính** tốn thêm **2,89 giây ở trung vị** và **6,54 giây ở mốc 95%**. Ước tính cộng thời gian tìm QLVB và thời gian BGE đã đo riêng cho từng câu trên CPU. Với cách nhẹ hơn là thêm một ghi chú khớp từ vào danh sách cũ, phần xử lý tăng trung bình **9,3 mili giây** mỗi lượt. Trong 56 lượt cần gọi BGE cho bước này, riêng thời gian chấm có trung vị **120 mili giây** và mốc 95% **165 mili giây**. Các phép đo bắt đầu khi mô hình đã sẵn sàng. Chi phí gọi API bên ngoài là **0 USD/lượt**. Chi phí máy và thời gian đọc của người dùng chưa được đo. [Số liệu thời gian](expert-summary-1000.json)

Bước tìm sâu với tối đa hai ứng viên tốn thêm trung bình **0,51 giây/lượt**, trung vị **0,42 giây**, mốc 95% **1,01 giây**, trên cả 1.000 lượt. Nếu cộng cả bước này vào lần đầu mở danh sách ghép ở 148 trang nói trên, trung vị ước tính thành **3,53 giây** và mốc 95% thành **7,07 giây**. [Thời gian xử lý phần tìm sâu](deep-summary-1000.json)

## Phạm vi và ý kiến chuyên môn

Bộ 604 dùng để chọn cách làm. Bộ 1.000 gồm các câu khác và đã được dùng trong các nghiên cứu trước của repo. Cả 60 câu đã rút nguồn ở bộ này thuộc MLQA. Vì vậy, khi thử trên kho cá nhân, cần đưa thêm trường hợp thiếu nguồn ở các chủ đề khác. Mốc hữu ích cho thử nghiệm với người dùng là thời gian từ khi gõ câu hỏi đến khi chỉ ra được căn cứ và số lần dừng nhầm ở ghi chú đầu tiên. Bộ câu hỏi chỉ đo được việc hệ thống đưa ghi chú đó lên màn hình. [Nguồn và cách dựng bộ 604](../public-web/README.md) · [Nguồn và cách dựng bộ 1.000](../public-1000/README.md)

- **Tìm kiếm tiếng Việt.** Chuyên gia đề xuất dùng từ khóa để tìm ứng viên bên ngoài danh sách ngữ nghĩa và giữ bốn vị trí đầu khi thử đưa thêm nguồn vào trang. Nghiên cứu BEIR cung cấp bối cảnh cho việc đối chiếu BM25 với mô hình xếp hạng. [Thakur và cộng sự, BEIR](https://arxiv.org/abs/2104.08663)
- **Hành vi tra cứu.** Cho người dùng mở rộng ngay tại chỗ khi ghi chú đầu tiên có vẻ liên quan nhưng chưa đúng thứ họ nhớ. Đo thời gian tìm lại nguồn và số mục đã mở. Nghiên cứu của Teevan và cộng sự mô tả việc tìm lại thông tin qua nhiều bước. [Teevan và cộng sự, CHI](https://people.csail.mit.edu/teevan/work/publications/papers/chi04.pdf)
- **Ngôn ngữ và biên mục.** Trong 227 ghi chú ViRHE ở bộ phát triển có chín ghi chú dùng cùng một tiêu đề quy định. Tên chương trình, cơ quan hoặc chủ đề có sẵn giúp phân biệt chúng. Khi áp dụng, chỉ dùng trường đã có trong kho để tránh đưa vào manh mối người dùng thực tế không có.
- **Thống kê.** So sánh trên từng câu, đếm cả nguồn tìm thêm và nguồn bị đẩy ra. Theo dõi riêng câu có đáp án “Không” và câu thiếu tài liệu. Cách so sánh theo cặp cũng được dùng trong nghiên cứu đánh giá hệ thống tìm kiếm. [Smucker, Allan và Carterette](https://maroo.cs.umass.edu/pdf/IR-591.pdf)

## Cách kiểm tra lại

Dựng hai tệp `corpus.json` từ các nguồn đã ghi trong bộ 604 và bộ 1.000. Dùng Python có NumPy và Node.js. Các lệnh sau chạy từ thư mục gốc repo. Gán đường dẫn hai tệp kho cho `$corpus604` và `$corpus1000`. Gói dữ liệu mới lưu mã ghi chú, thứ tự, điểm chấm và thời gian từng câu. [Dữ liệu chấm lại](expert-replay.zip)

```powershell
$dir = 'evals/vietnamese-journeys/public-fusion'
$base = 'tmp/fusion-replay'
$passages = 'tmp/passage-replay'
$expert = 'tmp/expert-replay'
Expand-Archive -LiteralPath "$dir/replay-inputs.zip" -DestinationPath $base -Force
Expand-Archive -LiteralPath "$dir/passage-replay.zip" -DestinationPath $passages -Force
Expand-Archive -LiteralPath "$dir/expert-replay.zip" -DestinationPath $expert -Force
$banks = @(
  @{ n = 604; corpus = $corpus604; folder = 'public-web' }
  @{ n = 1000; corpus = $corpus1000; folder = 'public-1000' }
)
foreach ($bank in $banks) {
  $n = $bank.n
  $corpus = $bank.corpus
  $app = "evals/vietnamese-journeys/$($bank.folder)/positions.jsonl"
  $signals = "$base/signals-$n.json"
  $prior = "$expert/passage-positions-$n.json"
  $rows = "$expert/expert-rows-$n.json"
  python "$dir/passage_rescue.py" evaluate --corpus $corpus --app $app --signals $signals --base-policy "$base/policy.json" --scores "$passages/passage-scores-$n.json" --policy "$passages/passage-policy.json" --out "$expert/passage-summary-$n.json" --receipt $prior
  python "$dir/score_expert_choices.py" --corpus $corpus --app $app --signals $signals --rows $rows --out "$expert/expert-summary-$n.json"
  node "$dir/verify_expert_choices.cjs" $corpus $rows "$expert/expert-summary-$n.json" $prior $signals
  if (Test-Path "$expert/deep-$n.json") {
    python "$dir/verify_deep_slot.py" --corpus $corpus --signals $signals --rows $rows --deep "$expert/deep-$n.json" --out "$expert/deep-summary-$n.json"
  }
}
python "$dir/check_passage_margin.py" --corpus $corpus604 --scores "$passages/passage-scores-604.json" --out "$expert/expert-margin-604.json"
```

Để chấm lại bằng mô hình trên CPU, dùng `expert_choices.py` với các đối số `--corpus`, `--signals`, `--prior`, `--base-policy`, `--model-dir` và `--out`. Với phép thử tìm sâu, `deep_slot.py` nhận `--corpus`, `--signals`, `--rows`, `--model-dir` và `--out`. Thư mục BGE phải chứa đúng phiên bản chương trình kiểm tra. Thời gian chờ sẽ phụ thuộc vào máy chạy.
