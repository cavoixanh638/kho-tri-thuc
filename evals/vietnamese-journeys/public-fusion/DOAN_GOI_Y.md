# Thử đưa ra một đoạn gợi ý khi app báo chưa đủ căn cứ

**Trên 1.000 câu, việc đọc lại một đoạn ngắn giúp người dùng thấy đúng ghi chú sớm hơn ở 18 câu.** Số câu tìm đúng nguồn trước khi phải bấm **Xem tài liệu liên quan** tăng từ **821 lên 839/940**. Bước mới cũng đưa ra 15 gợi ý không trúng ghi chú đối chiếu. Vì vậy, cách dùng phù hợp hơn là cho người dùng chủ động mở đoạn gợi ý khi muốn kiểm tra tiếp.

Phép thử ngày 01/12/2026 lấy phương án ghép app với QLVB đã đo trước đó làm mốc. Cả hai phương án đều cho bấm **Tìm gần đúng** ở trang mặc định trống và áp dụng cùng bộ lọc ban đầu. Điểm khác biệt chỉ xuất hiện khi bộ lọc này báo chưa đủ căn cứ. Các lượt chấm mô hình chạy thật trên CPU. Giao diện được mô phỏng từ bản ghi của app. [Phương án dùng để đối chiếu](KET_QUA.md)

## Trên màn hình kết quả

Bộ kiểm tra có 940 câu có nguồn trong kho và 60 câu đã rút nguồn. Trong ba cột giữa, số lớn hơn tốt hơn. Ở cột cuối, số nhỏ hơn tốt hơn.

| Quy trình | Đúng ngay mục đầu / 940 | Trong ba mục / 940 | Trong năm mục / 940 | Vẫn gợi ý khi thiếu nguồn / 60 |
| --- | ---: | ---: | ---: | ---: |
| Bộ ghép đã thử trước đó | 802 | 821 | 821 | 5 |
| Thêm một đoạn khi vượt ngưỡng kiểm tra | **820** | **839** | **839** | 7 |
| Mở hết danh sách liên quan ở phương án cũ | 849 | 889 | 892 | 60 |
| Mở hết danh sách liên quan ở phương án mới | 849 | 889 | 892 | 60 |

Tỷ lệ tìm đúng trong năm mục tăng từ **87,3% lên 89,3%**. Nếu người dùng luôn mở cả danh sách liên quan, cả hai phương án đều đạt **94,9%**. Ở lượt xem hết, có một câu mới đúng ngay mục đầu và một câu khác mất vị trí đầu. Tập câu đúng trong năm mục giống hệt nhau. [Kết quả và đối chiếu theo từng cặp](passage-summary-1000.json)

Trong 146 câu mà phương án cũ báo chưa đủ căn cứ, bước mới xem xét 412 đoạn và đưa ra **33 gợi ý**. Có 18 gợi ý trúng ghi chú gốc (**54,5%**), 13 gợi ý trỏ sang ghi chú khác dù kho có nguồn và hai gợi ý xuất hiện khi nguồn đã được rút. Trong 18 câu tìm đúng thêm, tài liệu vốn đứng đầu danh sách xem thêm ở 17 câu và đứng thứ hai ở một câu. Phần tìm rộng hơn đã xét ứng viên ngoài danh sách ban đầu ở 121 câu, nhưng không đưa thêm nguồn đúng từ bên ngoài vào kết quả hiển thị trên bộ này.

Với **19 câu có đáp án “Không”**, số câu tìm đúng trước khi mở danh sách liên quan tăng từ **14 lên 16**. Hai câu tăng thêm dùng cùng mẫu hỏi về việc có sòng bạc trong khách sạn. Cả hai đoạn trích đều ghi rõ tiện ích đó chỉ có ở địa điểm gần khách sạn. Ở một câu phủ định khác, hệ thống đưa nhầm đoạn nói về xuất trình giấy tờ khi người dùng hỏi về việc lưu bản sao và công chứng. Với **35 câu có đáp án “Có”**, hai phương án cùng đạt **30/35** ở lượt này. [Bộ WebFAQ](https://huggingface.co/datasets/PaDaS-Lab/webfaq) · [Câu số 48 của Sở Công Thương Đồng Nai](https://sct.dongnai.gov.vn/vi/news/De-an-06/de-an-06-cua-chinh-phu-tuyen-truyen-va-pho-bien-phap-luat-50-cau-hoi-thuong-gap-ve-de-an-06-cua-thu-tuong-chinh-phu-6051.html)

## Chọn đoạn thế nào?

1. Khi người dùng bấm tìm và bộ ghép đã có kết quả đủ tin cậy, hệ thống trả trang đó. Bước bổ sung chỉ xử lý các trang còn trống.
2. Ghi chú được chia thành những đoạn nguyên văn dài tối đa hai câu và 80 từ. Chỉ mục BM25 tìm đoạn có những từ đặc trưng của câu hỏi. BGE đọc riêng từng đoạn được chọn, tối đa ba đoạn.
3. Luôn xem xét ghi chú đứng đầu danh sách liên quan cũ. Khi app và QLVB chọn hai mục đầu khác nhau hoặc app không có ứng viên, xét thêm ghi chú từ 25 hạng đầu mỗi bên và tìm trong toàn kho một ghi chú nằm ngoài tập ban đầu. Khi hai bên cùng chọn một mục, chỉ tìm đoạn trong tập ứng viên ban đầu.
4. Nếu đoạn đứng đầu theo BGE vượt cả ngưỡng điểm và ngưỡng khớp từ, hiện **một ghi chú kèm đoạn trích**. Người dùng vẫn có thể mở danh sách tối đa năm mục để xem tiếp. Điểm dùng để chọn một đoạn đáng đọc, chưa đủ để tự kết luận đáp án.

Chương trình chỉ dùng truy vấn, nội dung đã lập chỉ mục, thứ hạng và điểm mô hình khi chọn đoạn. Đáp án được dùng để chọn ngưỡng trên bộ 604 và để chấm kết quả sau đó. Ba mức độ khớp từ được thử trên bộ 604. Với mỗi mức, chọn ngưỡng BGE sao cho không thêm gợi ý nào ở các câu đã rút nguồn, rồi ưu tiên phương án tìm đúng nhiều ghi chú nhất. Quy tắc đã khóa dùng mức khớp từ có trọng số ít nhất 25% và điểm BGE ít nhất −2. [Mã chọn đoạn](passage_scores.py) · [Mã chọn ngưỡng và chấm](passage_rescue.py)

Trên bộ 604 dùng để chọn tham số, 63 trang cần đọc lại. Hệ thống đưa thêm 21 gợi ý, trong đó 13 đúng và tám trỏ sang ghi chú khác. Số câu đúng trong năm mục tăng từ **498 lên 511/568**. Số câu thiếu nguồn vẫn có gợi ý giữ ở **6/36**. Kiểm chéo năm nhóm theo ghi chú gốc cho cùng tổng 13 câu tìm đúng thêm, với bộ ghép cũ đã khóa. Quy tắc bổ sung được khóa trước khi tính điểm đoạn trên 1.000 câu còn lại. Bộ 1.000 này từng dùng để đánh giá các phương án trước. Toàn bộ 60 câu rút nguồn trong đó thuộc MLQA. [Số liệu bộ 604](passage-summary-604.json)

## Thời gian và chi phí

Trên bộ 1.000, bước mới chạy ở **146/852 lượt bấm**. Chỉ tính các lượt cần đọc lại, thời gian tăng thêm có trung vị **0,20 giây** và mốc 95% **0,28 giây**. Tính trên cả 852 lượt, mức tăng trung bình là **0,033 giây/lượt bấm**. Đây là thời gian tra chỉ mục và chấm đoạn sau khi đã nạp mô hình. Lập chỉ mục đoạn cho cả kho mất **0,18 giây**, thực hiện một lần trong phép thử. Chi phí gọi API bên ngoài là **0 USD/lượt**. Phép đo chưa gồm thời gian người dùng đọc.

## Kiểm tra lại

Dựng hai tệp kho theo hướng dẫn của [bộ 604](../public-web/README.md) và [bộ 1.000](../public-1000/README.md). Gói mới chỉ lưu mã ghi chú, mã kiểm đoạn trích, điểm, thời gian và ngưỡng đã khóa. Có thể chấm lại bằng Python có NumPy, sử dụng các điểm BGE đã đo sẵn.

```powershell
$dir = 'evals/vietnamese-journeys/public-fusion'
$base = 'tmp/fusion-replay'
$passages = 'tmp/passage-replay'
Expand-Archive -LiteralPath "$dir/replay-inputs.zip" -DestinationPath $base -Force
Expand-Archive -LiteralPath "$dir/passage-replay.zip" -DestinationPath $passages -Force
python "$dir/passage_rescue.py" evaluate --corpus $corpus604 --signals "$base/signals-604.json" --app evals/vietnamese-journeys/public-web/positions.jsonl --base-policy "$base/policy.json" --scores "$passages/passage-scores-604.json" --policy "$passages/passage-policy.json" --out "$passages/result-604.json"
python "$dir/passage_rescue.py" evaluate --corpus $corpus1000 --signals "$base/signals-1000.json" --app evals/vietnamese-journeys/public-1000/positions.jsonl --base-policy "$base/policy.json" --scores "$passages/passage-scores-1000.json" --policy "$passages/passage-policy.json" --out "$passages/result-1000.json"
```

Thêm `--receipt` cùng đường dẫn tệp để xuất danh sách hiển thị ở từng câu. Để tính lại điểm đoạn từ đầu, chạy `passage_scores.py` với cùng kho, điểm gốc, bản ghi app, cấu hình gốc và thư mục mô hình BGE đã xác minh. Hai bộ đã được kiểm lại theo từng mã câu và phát lại từ các gói số liệu. Tất cả 592 đoạn đưa vào BGE đều đối chiếu được với văn bản gốc trong kho. [Điểm của phép thử mới](passage-replay.zip) · [Dữ liệu của bộ ghép ban đầu](replay-inputs.zip)
