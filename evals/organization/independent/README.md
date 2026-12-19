# G08 · Đánh giá độc lập tự phân nhóm / gợi ý liên quan

[Xem kết quả thử gợi ý trên hai tập gồm 40 và 56 đoạn tiếng Việt](experiment-20261219.md) · [Thử gợi ý nhóm khi đã có một ví dụ](topic-examples-experiment-20261219.md).

**Mốc B / G3 — KT-103/107/110/129, ORG-01/02/08, LINK-04, GATE-07, U06/U22/U23.** Không sửa chính sách runtime, SearchService, UI, schema hay bộ chuẩn tìm kiếm. Chưa có gold độc lập: **QUALITY_NOT_RUN**.

## Nguồn và tách tập

- [Fixture 40 đoạn văn](../../../apps/backend/catalog/fixtures/g08_independent.json): 20 bài XQuAD tiếng Việt × 2 đoạn khác nhau; bản dịch do người dịch chuyên nghiệp thực hiện, không phải AI soạn. Tác giả Mikel Artetxe, Sebastian Ruder, Dani Yogatama (2019), dựa trên SQuAD v1.1 và Wikipedia. [Bài báo](https://arxiv.org/abs/1910.11856) · [dữ liệu khóa tại commit 99910ec](https://github.com/google-deepmind/xquad/blob/99910ec0f10151652f6726282ca922dd8eb0207a/xquad.vi.json) · [giấy phép CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Mỗi đoạn có vị trí bài/đoạn, URL, ID câu nguồn; ngày lấy 15/12/2026. Giữ nguyên văn, ánh xạ tên bài sang tiếng Việt, xáo trộn ID trung lập; nội dung dẫn xuất cũng theo CC BY-SA 4.0.
- Tập holdout khóa ở commit 56f3409 trước khi đo. Khi chọn, loại đoạn có bất kỳ ID câu hỏi nào đã được chọn trong `evals/vietnamese-journeys/public-web/selection.json` (200 câu XQuAD). Không dùng làm tập chỉnh ngưỡng; corpus 40/36 cũ là đối chứng/phát triển, không phải gold người dùng. Không tuyên bố đại diện mọi loại tài liệu Việt hoặc không trùng ngữ nghĩa với tất cả tập công khai.
- Taxonomy thử riêng: 20 Topic, 9 Tag, 3 Project giả lập. Không tạo nhóm trong kho thật. Item chỉ có mã trung lập làm title và nguyên văn đoạn làm note; tên bài nguồn/đáp án không đưa vào Item. Các nhóm dự án không có lời khai riêng; không suy diễn nhãn dự án thật.
- Nhãn nguồn bài và cặp cùng bài là **positive anchors** dùng để đo khả năng tìm lại dấu hiệu đã biết, không coi mọi nhóm khác/cặp khác là sai, không coi là nhãn ngữ nghĩa hoặc xác nhận người dùng. Báo cáo proxy tách hẳn.

## Chấm mù trước khi xem dự đoán

Có sẵn [phiếu chấm mù trống (JSON)](review-template.json) gồm đủ 40 đoạn và danh sách nhãn. Tải riêng tệp này, không mở fixture chứa tên bài hoặc CI log khi chấm. Có thể tạo lại tệp tương đương từ gốc repo với Python 3.11+ (không cần Django/network):

```sh
python evals/organization/independent/run.py prepare --out g08-review.json
```

Gửi **chỉ** tệp sinh ra cho người chấm độc lập; không gửi fixture gốc, bản kết quả máy, CI log, tên bài nguồn hoặc báo cáo proxy. Mỗi dòng có ID, văn bản và hai ô trống `assignments: null`, `related: null`. Người chấm đọc tất cả 40 mục và taxonomy cho phép:

1. `assignments`: liệt kê đầy đủ nhãn đáng gán theo đúng chuỗi `topic:`, `tag:`, `project:` trong allowed_assignments, ưu tiên nhóm có căn cứ. Nếu không có nhóm phù hợp ghi `[]`; nếu chưa chấm để `null`. Không gán Project theo từ khóa chung.
2. `related`: liệt kê toàn bộ ID mục khác thực sự hữu ích/liên quan dựa trên văn bản, không tự mặc định cùng nhóm là liên quan; không có mục phù hợp ghi `[]`, chưa chấm để `null`. Không tự liên kết với chính mình. Có thể đánh giá hai chiều khác nhau nếu tiện ích khác nhau.
3. Khóa phiếu đã chấm trước khi xem kết quả máy; điền bí danh người chấm, thời điểm ISO 8601 kèm múi giờ và `attest_before_results: true` chỉ khi đúng thực tế. Giữ phiếu ngoài Git nếu có nhận xét riêng. Có thể hai người chấm độc lập, so bất đồng trước khi chốt một phiếu. Scorer xác minh hash/taxonomy/ID/nội dung, từ chối giá trị không hợp lệ và phiếu đã điền thiếu xác nhận; xác nhận là tự khai, không phải chứng nhận bên ngoài.
4. Không đổi nhãn sau khi nhìn kết quả. Nếu cần sửa thuật toán, dùng tập phát triển riêng, khóa một holdout mới độc lập trước khi so sánh; không dùng 40 đoạn này để chỉnh rồi gọi là kiểm định.

## Chạy trên PostgreSQL cách ly

Chỉ chạy test trên database thử do Django tạo, không chạy shell ghi vào database đang dùng. Cấu hình môi trường QA PostgreSQL và khóa giả lập theo quy trình repo; không dùng Drive, Gemini hoặc mô hình trả phí. Khi dùng Compose tạo project/volume riêng, sau khi khởi động stack thử, chạy:

```sh
docker compose -p kt-g08-qa --env-file /path/to/qa-only.env exec -T api python manage.py test catalog.test_g08_organization_quality --verbosity 2 > g08-test.log 2>&1
```

Hoặc trong checkout backend đã cấu hình DB thử, từ `apps/backend`:
```sh
python manage.py test catalog.test_g08_organization_quality catalog.test_organization catalog.test_parallel_org_review catalog.test_explorer --verbosity 2
```

TestCase tạo dữ liệu riêng rồi rollback; kiểm vendor PostgreSQL, chạy `organize_item` với SearchService hiện tại; đọc endpoint thật `/api/v1/items/{id}/related` (chỉ results, không cộng backlinks/same_group) theo đúng thứ tự API, cắt 5 mục. Giữ 40 Item và nguyên văn, không tạo taxonomy. In hai dòng JSON mã an toàn: `G08_PREDICTIONS_JSON=`, `G08_SOURCE_ANCHOR_JSON=`. Không cần dự đoán nào để tạo phiếu. CI chung khám phá test mới khi chạy `manage.py test`; không sửa workflow. Chỉ dùng log từ lượt test đã thành công, không ghép nhiều run.

Từ gốc repo sau khi có log thành công và phiếu đã khóa:
```sh
python evals/organization/independent/run.py extract --log g08-test.log --out g08-predictions.json
python evals/organization/independent/run.py score --predictions g08-predictions.json --review g08-review.json --out g08-report.json
```

Có thể chạy score với phiếu trắng để có thống kê hành vi và proxy; gold vẫn NOT_RUN. Tệp đích không được tồn tại để tránh ghi đè. Dùng `--verbosity 2` để thấy từng tên ca. Kiểm SHA, version, trạng thái test và log; không xem CI xanh là nghiệm thu chất lượng.

## Công thức

| Chỉ tiêu | Tử / mẫu |
| --- | --- |
| Precision auto | Số nhãn tự gán đúng / số nhãn tự gán trên mục đã chấm |
| Recall nhãn | Số nhãn đúng / số nhãn gold |
| Coverage mục đủ chứng cứ | Số mục gold có nhãn và có ít nhất một auto / số mục gold có nhãn |
| Coverage đúng | Số mục gold có ít nhất một auto đúng / số mục gold có nhãn |
| Gán nhầm Project | Số auto Project ngoài gold / số auto Project trên mục đã chấm |
| Bài phải sửa | Số mục có thêm hoặc bỏ nhãn / số mục đã chấm nhãn |
| Số lượt sửa tối thiểu | Tổng nhãn thiếu + nhãn thừa, một thêm hoặc bỏ = một lượt; không phải click UI |
| Chưa phân loại | Số mục classification_status=unclassified / toàn bộ; báo riêng số mục không có auto |
| Related precision@5 | Số gợi ý đúng trong top 5 / số gợi ý thực trả top 5 của mục đã chấm related |
| Related recall@5 | Số gợi ý đúng top 5 / tổng mục liên quan gold (theo hướng truy vấn) |
| Related hit@5 | Số mục có ít nhất một gợi ý đúng / số mục gold có ít nhất một related |

Mẫu số 0 => null (NOT_RUN), không biến thành 100%. Phiếu một phần chỉ chấm các dòng đã xét tương ứng, không biến null thành âm tính. Chất lượng nhãn và related độc lập; đánh giá đầy đủ mới có 40/40 ở cả hai. Không đặt ngưỡng PASS mới.

## Bảo toàn quyết định

Test mới kiểm pin/manual qua lần chạy worker lặp, bỏ folder qua explorer rồi reprocess, thêm lại chủ động, accept/undo, pin/undo, reject/undo và RelatedItem đã dismissed không tự kích hoạt lại. Accept đã hoàn tác chỉ khôi phục trạng thái trước quyết định, không tự tạo exclusion cho worker tương lai; accept thủ công chưa ghim vẫn phải được giữ qua worker và thay đổi văn bản. Reject review hiện chỉ theo session; không bảo đảm tồn tại qua phiên mới hoặc tự chặn worker. Bỏ Topic qua explorer có exclusion bền vững. Không mở rộng sang migration/tag/project exclusion trong G08; B05/G00 cần xử lý riêng. Test pair dismissal dùng provider cố định để kiểm persistence, không tính là đo recall.

## Đối chiếu kết quả cũ và giới hạn

- `evals/organization/results.json`: 40 fixture do model viết, gồm 20 bản sao, 100% precision/expected coverage, 20/20 cặp theo ngưỡng đã chỉnh trên chính tập đó, 6 mục chưa phân loại. Không độc lập.
- `evals/vietnamese-journeys/results-windows-after.json`: 36 ghi chú thử (20 phát triển, 16 giữ lại), gold `model_authored_provisional`: precision 19/22; recall 19/32; coverage 17/30; 16/36 cần sửa; 3/6 abstention đúng. Ghim M01 và bỏ nhãn sai M14 có bằng chứng trước đây. Không đổi quy tắc vì chưa có cải thiện gold độc lập.
- 40 đoạn XQuAD là nội dung thực công khai nhưng không phải kho người dùng, chủ yếu đoạn bách khoa, chưa phủ dự án thật, media, hoặc ngôn ngữ ghi nhớ. Phiếu chấm trống và phép đo anchor chỉ là bước chuẩn bị. Sau tích hợp chạy lại test G08 trên bản ghép; người chấm độc lập chốt gold, rồi chấm. G00 cập nhật tài liệu chung. Rollback: revert các tệp G08, không migration hay dữ liệu runtime.
