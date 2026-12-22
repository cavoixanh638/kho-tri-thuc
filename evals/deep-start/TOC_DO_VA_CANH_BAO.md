# Tìm nguồn khác nhanh hơn đến đâu và khi nào cần kiểm tra lại?

**Ngày 22/12/2026.** Với cùng 1.000 câu công khai, 668 lượt tìm sâu mất dưới hai giây. Trước đó có 38 lượt. Trong 940 câu có tài liệu, ứng dụng vẫn đưa đúng nguồn vào năm gợi ý của 920 câu. Không mất câu nào từng tìm đúng, cũng chưa tìm thêm được câu nào trong 20 câu còn trượt.

## Đọc kết quả trên màn hình

Bấm **Tìm nguồn khác** để dùng lại câu hỏi vừa nhập. Nếu có dòng **Chưa đủ căn cứ để trả lời**, hãy mở các ghi chú để kiểm tra hoặc chọn **Thêm chi tiết**. Bạn vẫn xem được tối đa năm nguồn. Cảnh báo cho biết ứng dụng thấy ít bằng chứng phù hợp. Tài liệu cần tìm có thể vẫn ở trong danh sách.

Có 45 lần hiện cảnh báo trong 1.000 lượt. Phân loại theo kết quả tra cứu thực tế cho thấy mức độ hữu ích của lời nhắc.

| Trong lúc thử | Số câu | Có cảnh báo | Không có cảnh báo |
| --- | ---: | ---: | ---: |
| Đã chủ động rút tài liệu chứa đáp án khỏi kho | 60 | 31 | 29 |
| Tài liệu còn trong kho nhưng nằm ngoài năm gợi ý | 20 | 5 | 15 |
| Nguồn đúng nằm trong năm gợi ý | 920 | 9 | 911 |

Cả 19 câu có đáp án **“Không”** đều có nguồn đúng trong năm gợi ý và không câu nào bị cảnh báo. Cả 60 câu đã rút nguồn đều vẫn có năm gợi ý. Có 29 câu trong nhóm này chưa được cảnh báo. Ngay cả khi không thấy lời nhắc, bạn vẫn cần mở nguồn để xác nhận nội dung.

## Thời gian người dùng phải chờ

Đo thời gian xử lý của dịch vụ tìm kiếm trên cùng máy Windows. Mỗi câu được tìm theo cách mặc định, sau đó tìm sâu bằng nguyên văn câu hỏi. Hai lượt được tính giờ riêng. Bảng chỉ tính bước tìm sâu, chưa tính thời gian vẽ giao diện.

| Chỉ số | Sau PR #118 | Bản mới |
| --- | ---: | ---: |
| Số lượt dưới 2 giây | 38/1.000 | 668/1.000 |
| Trung vị | 5.998,3 ms | 147,5 ms |
| Thời gian mà 95% số lượt không vượt quá | 11,86 giây | 10,93 giây |
| Trung bình của 999 lượt sau lượt đầu | 6,31 giây | 2,59 giây |
| Lượt đầu gồm tạo chỉ mục cho 940 ghi chú | 10 phút 39 giây | 10 phút 20 giây |

Trong lần đo mới, **663 câu** đi theo cách xử lý nhanh, trung vị 134 ms. **337 câu** vẫn cần xử lý đầy đủ, trung vị 7,83 giây. Cả 663 lượt nhanh và 5 lượt xử lý đầy đủ kết thúc trong dưới hai giây, tổng cộng 668 lượt. Cả hai lần đo bắt đầu với bộ nhớ đệm véc-tơ trống. Khi dữ liệu đã được chuẩn bị trước, người dùng có thể tránh phần lớn thời gian tạo chỉ mục ở lượt đầu.

Hai lần chạy diễn ra khác ngày. Ngay cả cách tìm mặc định giữ nguyên mã xử lý cũng có trung vị khác nhau, lần lượt 965 ms và 275 ms. Vì vậy, tỷ lệ giữa hai số trung vị trong bảng chưa cho biết riêng phần cải thiện do thay đổi thuật toán.

**Đối chứng trên cùng tiến trình.** Lấy 25 câu cách đều nhau, từ chỉ số 0 đến 960, cách 40 câu một lần. Dùng cùng cơ sở dữ liệu tạm, cùng bộ nhớ đệm đã chuẩn bị và cùng mã 5c42a0a. Sau khi làm nóng bằng câu ở chỉ số 999, chạy mỗi câu hai lần. Lần lượt đổi thứ tự bật và tắt nhánh nhanh bằng tham số nội bộ `allow_shortcut` của hàm xếp hạng. Phép đo bổ sung này dùng chặn mạng trong Python và không tính vào 1.000 lượt của bảng trên.

| Trên cùng 25 câu | Tắt nhánh nhanh | Bật nhánh nhanh |
| --- | ---: | ---: |
| Trung vị | 5,30 giây | 0,21 giây |
| Trung bình | 5,90 giây | 3,62 giây |
| Số lượt dưới hai giây | 2/25 | 15/25 |
| Cặp câu hỏi và ghi chú cần BGE chấm lại | 339 | 210 |
| Phân vị 95 | 11,91 giây | 11,95 giây |

Cả 25 câu giữ ba vị trí đầu và giữ nguyên kết quả đúng hoặc trượt. Mẫu nhỏ này xác nhận lợi ích ở các câu có độ khớp cao. Thời gian chờ ở nhóm chậm nhất hầu như giữ nguyên.

## Tìm đúng đến đâu?

Bộ chấm so mã của từng ghi chú với danh sách nguồn được chấp nhận cho câu hỏi đó. Một câu đạt khi người dùng có thể mở đúng tài liệu trong số gợi ý đang xét. Phép thử không chấm nội dung câu trả lời do AI tạo ra.

| Người dùng xem | Sau PR #118 | Bản mới |
| --- | ---: | ---: |
| Mục đầu tiên khi tìm sâu | 872/940 | 872/940 |
| Ba mục đầu khi tìm sâu | 906/940 | 906/940 |
| Năm mục đầu khi tìm sâu | 920/940 | 920/940 |
| Năm mục đầu khi tìm mặc định | 392/940 | 392/940 |

Đối chiếu từng câu cho thấy cả 1.000 trang tìm mặc định giữ nguyên. Ba vị trí đầu khi tìm sâu cũng giữ nguyên thứ tự ở 1.000 câu. Hai vị trí cuối thay đổi ở 606 câu, trong đó 560 câu có ít nhất một nguồn khác trước. Cả 392 câu tìm được bằng cách mặc định đều tiếp tục tìm được khi bấm nút.

## Vì sao nhanh hơn?

- [Bộ xếp hạng](../../apps/backend/search/deep_ranking.py) kết hợp kết quả tìm theo từ khóa và theo nghĩa. Khi đã có năm ứng viên và điểm của nguồn dẫn đầu đạt ngưỡng sẵn có, ứng dụng giữ ba nguồn đầu. Để chọn hai nguồn cuối, ứng dụng so từng phần nhỏ của câu hỏi với nội dung ghi chú bằng MaxSim. Mỗi cách tìm đóng góp tối đa tám ứng viên, bỏ trùng trước khi so.
- Nhờ vậy, [dịch vụ tìm sâu](../../apps/backend/search/deep_sources.py) có thể bỏ qua lượt truy vấn mở rộng và bước dùng BGE đọc lại từng cặp câu hỏi và ghi chú. Khi điểm chưa đủ, thiếu kết quả so sánh, có cụm từ đặt trong ngoặc kép, có chi tiết bổ sung hoặc đã chọn một phần văn bản trích riêng, ứng dụng vẫn dùng quy trình đầy đủ. Quyền đọc, bộ lọc và trạng thái xóa đều được kiểm tra lại trước khi hiển thị.
- [API tìm kiếm](../../apps/backend/search/api.py) chỉ thêm `evidence_status` với giá trị `insufficient` khi tìm sâu theo câu hỏi gốc, có kết quả và bằng chứng yếu. Nhánh kiểm tra phải trả về `withheld`, điểm kiểm tra dưới 0,025 và điểm BGE thô của **từng nguồn còn hiển thị** dưới −4. Một nguồn khớp mạnh được bổ sung ở vị trí cuối có thể ngăn cảnh báo. Các điểm này dùng để quyết định hiện lời nhắc, không biểu thị xác suất câu trả lời đúng.

## Kiểm tra bổ sung trước khi gộp PR #120

Đã tái hiện và sửa lỗi nhận diện cụm từ trong dấu «…» và ＂…＂. Cả hai kiểu này nay đều giữ quy trình tìm đầy đủ như dấu “…” và dấu kép thẳng. Ứng dụng cũng kiểm tra loại tệp và kích thước tệp mô hình trước khi chọn nhánh nhanh để tránh dùng nhánh này khi tải dở. Việc kiểm tra mã băm của tệp thuộc bước chuẩn bị mô hình.

Sau khi sửa, 33 bài kiểm tra tìm kiếm đều đạt. Đã đối chiếu hai điều kiện vừa sửa với bộ tệp mô hình đã xác minh và toàn bộ 1.000 câu gốc. Không câu nào đổi cách xử lý. Chấm lại nhật ký cũ vẫn cho 920/940 nguồn. Thời gian trong bảng được đo trên mã 5c42a0a, trước lần sửa này.

## Phạm vi và cách đối chiếu

- [Bản đối chiếu sau PR #118](https://github.com/cavoixanh638/kho-tri-thuc/commit/e9733c010eefc67ea6b8a8f459844c663694b333) và [mã được đo](https://github.com/cavoixanh638/kho-tri-thuc/commit/5c42a0a1fa039d4838e3ea35c71e1a2fff0c6d3b) dùng cùng [bộ dữ liệu công khai](../vietnamese-journeys/public-fusion/TIM_SAU_NGOAI_TUYEN.md). Đã xem lại các kết quả lưu sẵn trên bộ 604 và bộ 1.000 khi chọn phương án. Đây là phép kiểm tra hồi quy trên bộ quen thuộc. Toàn bộ 60 câu rút nguồn đều thuộc MLQA. Khả năng nhận biết trên các kho khác còn chưa rõ.
- Chạy một lượt đủ 1.000 câu từ đầu trong Windows AppContainer không có quyền mạng, dùng PostgreSQL 18 tạm và hai mô hình BGE cục bộ. Kiểm tra kết nối IPv4 và IPv6 đều bị chặn. Tiến trình tìm chỉ nhận câu hỏi, ghi chú, đường dẫn nguồn và bộ lọc. Tiến trình chấm giữ đáp án riêng. Không dùng tài liệu cá nhân hay API trả phí.
- [Số liệu tổng hợp và mã kiểm tra SHA-256](ket-qua-20261222.json) cho phép đối chiếu phiên bản, đầu vào, nhật ký, số lần cảnh báo và thời gian chờ. Nhật ký từng câu được lưu ngoài Git.

Để đo lại, chuẩn bị dữ liệu và mô hình theo [hướng dẫn G05](README.md). Dùng tệp `.default.jsonl` của lượt chạy trên mã đối chiếu. Nếu chưa có tệp, chạy phép đo hai cấu hình trên bản đối chiếu để tạo tệp trước. Thay đường dẫn mẫu bằng vị trí tệp trên máy.

```sh
python -m unittest discover -s evals/deep-start -v
python evals/deep-start/benchmark.py --pg-bin /path/to/postgresql/bin --model-dir /models/bge-m3 --reranker-dir /models/bge-reranker-v2-m3 --corpus /public-qa-1000/corpus.json --raw-dir /public-qa-1000/input --reference-journal /private/after118.default.jsonl --stage-dir /private/stage --timeout 28800 --out /private/fast1000.json
```

Công cụ kiểm tra đủ 1.000 mã câu theo thứ tự và hai danh sách kết quả của từng câu so với bản đã công bố trước khi chấp nhận nhật ký cũ. Khi có `--reference-journal`, công cụ chỉ chạy cấu hình đang dùng. Báo cáo kiểm tra cả thay đổi ở ba vị trí đầu, việc hiển thị gợi ý khi thiếu nguồn và cảnh báo ở câu có đáp án “Không”. Hãy đọc riêng số cảnh báo nhầm và thời gian chờ khi quyết định sử dụng.

Để quay lại cách tìm trước đây, hoàn tác thay đổi của nhánh này và xây dựng lại giao diện. Không cần chuyển đổi cơ sở dữ liệu hay tạo lại véc-tơ.
