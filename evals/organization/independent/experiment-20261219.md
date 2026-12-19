# G08 · Thử gợi ý đoạn liên quan bằng văn bản tiếng Việt

Ngày 19/12/2026, cách thử TF-IDF đưa đoạn cùng bài vào năm gợi ý đầu cho **33/40 đoạn**. Khi áp dụng cùng công thức lên 56 đoạn từ những bài khác, kết quả là **46/56 đoạn**. Mỗi đoạn trong hai tập đều có đúng một đoạn khác cùng bài để đối chiếu.

Hai con số này đo khả năng tìm lại đoạn cùng bài nguồn. Người đọc có thể thấy đoạn khác bài hữu ích hơn. Chưa có người độc lập đánh giá mức hữu ích của từng gợi ý nên ứng dụng vẫn giữ quy tắc hiện tại.

## Kết quả trên hai tập

| Phép đo | Ứng dụng trên 40 đoạn | TF-IDF trên 40 đoạn | TF-IDF trên 56 đoạn khác |
| --- | ---: | ---: | ---: |
| Có gợi ý | 0/40 | 40/40 | 56/56 |
| Đoạn cùng bài đứng đầu | 0/40 | 23/40 | 38/56 |
| Có đoạn cùng bài trong 3 vị trí đầu | 0/40 | 30/40 | 43/56 |
| Có đoạn cùng bài trong 5 vị trí đầu | 0/40 | 33/40 (82,5%) | 46/56 (82,1%) |
| Xác suất nếu lấy ngẫu nhiên 5 đoạn khác | 5/39 | 5/39 | 5/55 |

Đã chạy tác vụ phân nhóm cho 40 mục trên PostgreSQL 18 riêng và đọc trực tiếp kết quả của ứng dụng. Cả 12 bài kiểm thử đều đạt. Ứng dụng gán 24 nhãn cho 23 mục, 17 mục còn lại chưa có nhãn. Trong 40 mục có 15 mục nhận được chủ đề tương ứng với bài nguồn. Đây là hai việc riêng. Một mục đã có nhãn vẫn có thể thiếu gợi ý liên quan.

[Tác vụ hiện tại](../../../apps/backend/catalog/organization_job.py) lấy tối đa 12 từ khác nhau từ mỗi phần trong ba phần văn bản đầu tiên để tìm ứng viên. Để tạo gợi ý, [quy tắc so sánh](../../../apps/backend/catalog/organization_rules.py) đòi hỏi ít nhất sáu từ chung và hai tập từ của cặp văn bản đem so sánh phải trùng khít. Hai đoạn cùng bài thường có cách diễn đạt khác nhau. Kết quả 0/40 cho thấy giới hạn của quy tắc này trên bộ thử.

## Cách thử mới

Mỗi văn bản chỉ đưa vào bộ xếp hạng hai trường `id` và `text`. Bộ thử loại chính đoạn đang xét và từ chối đầu vào chứa nhãn, tên bài hay địa chỉ nguồn. Các từ đơn và cặp từ liền nhau được chuẩn hóa chữ thường và bỏ dấu. Trọng số của một từ bằng số lần xuất hiện nhân với `log((1 + N)/(1 + số đoạn chứa từ)) + 1`, trong đó N là số đoạn. So sánh bằng độ tương đồng cosin, bỏ điểm bằng 0 và lấy tối đa năm kết quả. Khi bằng điểm, dùng mã đoạn để giữ thứ tự ổn định. Chỉ khi chấm mới đối chiếu tên bài nguồn.

Đây là thí nghiệm trên tập nhỏ. Cách thử so mọi cặp văn bản có thể chậm trên kho lớn và vẫn có thể gợi ý tài liệu chỉ chung vài từ phổ biến. Cần người chấm độc lập đánh giá gợi ý sai, đặc biệt với các mục không có bài liên quan, trước khi cân nhắc dùng trong ứng dụng. Chưa có thay đổi ở tìm kiếm mặc định, cách tự gán nhãn hay quyền xem tài liệu.

## Nguồn và mức độ chồng lấn

Dữ liệu lấy từ [XQuAD tiếng Việt](https://github.com/google-deepmind/xquad/blob/99910ec0f10151652f6726282ca922dd8eb0207a/xquad.vi.json) của Mikel Artetxe, Sebastian Ruder và Dani Yogatama, theo [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Thông tin tác giả, nguồn và mã kiểm tra có trong [tập 40 đoạn](../../../apps/backend/catalog/fixtures/g08_independent.json).

Tập bổ sung bỏ 20 bài của tập đầu, rồi lấy hai đoạn đầu tiên theo thứ tự nguồn từ mỗi bài trong 28 bài còn lại. Cả 56 đoạn đều khác nhau. Trong số đó, 43 đoạn có tổng cộng 54 câu hỏi từng thuộc bộ 200 câu XQuAD của [lần thử tìm kiếm trước](../../vietnamese-journeys/public-web/selection.json). Cả 28 bài đều có câu trong bộ cũ. Hai tập được tách theo bài trong lần đo này và có chung một phần nguồn với lần thử tìm kiếm trước.

## Cách chạy lại

Từ thư mục gốc của repo, chạy trong môi trường Python có sẵn. Lệnh thứ hai cần bản XQuAD đã lưu riêng ở đường dẫn người chạy chọn. Chương trình kiểm mã Git của tệp trước khi đọc.

```sh
python -B -X utf8 evals/organization/independent/tfidf_experiment.py
python -B -X utf8 evals/organization/independent/tfidf_experiment.py --input /path/to/xquad.vi.json
python -B -X utf8 -m unittest discover -s evals/organization/independent
```

Cả sáu bài kiểm thử công cụ đều đạt. Xem [hướng dẫn chấm độc lập](README.md) để chạy lại phần có cơ sở dữ liệu và tạo phiếu không lộ kết quả máy.
