# G08 · Có thể gợi ý chủ đề từ một ví dụ đã phân nhóm không?

Khi mỗi chủ đề có sẵn một ví dụ, cách thử đưa đúng nhóm theo bài nguồn vào ba vị trí đầu ở 17/20 và 62/84 lượt. Khi rút ví dụ của nhóm cần tìm, cả 104 lượt vẫn có gợi ý thuộc nhóm khác. Vì vậy chưa nên tự gán nhãn hoặc dùng điểm cao nhất làm bằng chứng rằng chủ đề phù hợp.

## Cách thử

Tình huống giả định mỗi bài nguồn tương ứng với một nhóm. Một đoạn đầu đã được xếp vào nhóm đó. Khi có đoạn khác, hệ thống chỉ so văn bản mới với những ví dụ có sẵn. [Công thức TF-IDF](experiment-20261219.md) được giữ nguyên. Các đoạn cần xếp không được dùng làm ví dụ cho nhau. Bộ xếp hạng chỉ nhận mã và nội dung. Tên bài nguồn dùng để kiểm tra kết quả và tạo tình huống rút đúng ví dụ.

Trong [tập 40 đoạn](../../../apps/backend/catalog/fixtures/g08_independent.json), chọn đoạn đứng trước theo thứ tự trong từng bài nguồn làm ví dụ, rồi dùng đoạn còn lại để thử. Với 28 bài khác trong [XQuAD tiếng Việt](https://github.com/google-deepmind/xquad/blob/99910ec0f10151652f6726282ca922dd8eb0207a/xquad.vi.json), dùng đoạn thứ nhất làm ví dụ và thử riêng từng đoạn trong ba đoạn cuối. Phép thử tìm đoạn liên quan trước đó chỉ dùng hai đoạn đầu của mỗi bài trong nhóm 28 bài.

| Tập | Số ví dụ | Đúng nhóm ở vị trí đầu | Đúng nhóm trong 3 vị trí đầu | Vẫn gợi ý sau khi rút ví dụ đúng |
| --- | ---: | ---: | ---: | ---: |
| 20 bài ban đầu | 20 | 12/20 (60%) | 17/20 (85%) | 20/20 |
| 28 bài còn lại | 28 | 52/84 (61,9%) | 62/84 (73,8%) | 84/84 |

Kết quả đo mức trùng với bài nguồn khi có ví dụ. Chúng chưa cho biết mức độ phù hợp với cách phân nhóm của từng người. Không dùng số này để so trực tiếp với lượt tự phân loại không có ví dụ. Ứng dụng đang dùng không thay đổi.

## Cách chạy lại

Từ thư mục gốc của repo, dùng bản XQuAD đã lưu riêng. Chương trình kiểm mã Git của tệp và từ chối đoạn trùng trước khi chạy. Xem [nguồn, tác giả và điều kiện sử dụng](experiment-20261219.md#nguồn-và-mức-độ-chồng-lấn).

```sh
python -B -X utf8 evals/organization/independent/topic_examples_experiment.py --input /path/to/xquad.vi.json
python -B -X utf8 -m unittest discover -s evals/organization/independent
```
