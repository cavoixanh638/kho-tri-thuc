# Tìm nguồn khác và QLVB trên cùng 1.000 câu hỏi

Ngày 20/12/2026 · [Cách dùng Kho Tri Thức](../../README.md) · [Tốc độ và chi phí](README.md) · [Cách chọn câu hỏi](../vietnamese-journeys/public-1000/README.md)

**Nên giữ tìm mặc định và nút Tìm nguồn khác.** Khi chỉ nhớ ý, bấm nút một lần với câu hỏi gốc. Trong 940 câu có tài liệu, nguồn đúng đứng đầu ở 872 câu, nằm ở vị trí 2–5 trong 48 câu nữa và vắng trong năm gợi ý ở 20 câu. Nếu cần xác nhận một thông tin, hãy mở ghi chú để kiểm tra.

## Người dùng tìm được gì?

Một lượt đạt khi danh sách chứa đúng mã ghi chú được dùng để ra câu hỏi. Đây là phép đo tìm lại tài liệu. Bộ thử không chấm chất lượng câu trả lời do AI viết, khả năng tìm chính xác trang PDF hay thời gian người dùng đọc.

| Cách tìm | Đúng ngay mục đầu | Trong 3 mục đầu | Trong 5 mục đầu | Vẫn gợi ý khi đã rút nguồn |
| --- | ---: | ---: | ---: | ---: |
| Mặc định của Kho Tri Thức | 378/940 | 389/940 | 392/940 (41,70%) | 9/60 |
| QLVB trong lần đo ngày 29/11 | 763/940 | 861/940 | 896/940 (95,32%) | 60/60 |
| **Tìm nguồn khác** | **872/940** | **906/940** | **920/940 (97,87%)** | **60/60** |

- Nút **Tìm nguồn khác** giữ đủ 392 câu đã thấy nguồn khi tìm mặc định và tìm thêm 528 câu. Ở 19 câu có tài liệu trả lời **“Không”**, nút tìm đúng nguồn trong năm mục ở 19 câu, QLVB ở 17 câu.
- **60 câu đã rút nguồn** được tính riêng. Hệ thống vẫn có thể tìm ra bài gần chủ đề. Việc đưa ra một gợi ý không xác nhận bài ấy có đáp án. Cũng không thể suy ra tỷ lệ thành công trên kho cá nhân từ bộ câu hỏi này.

## Nếu thay cách tìm sâu bằng QLVB thì được gì, mất gì?

Ghép từng câu theo mã, giữ nguyên câu hỏi, kho 940 ghi chú và số mục người dùng được xem. Hai cột “chỉ” đếm những câu mà đúng một trong hai cách tìm được nguồn.

| Số mục xem | Cả hai tìm được | Chỉ Tìm nguồn khác | Chỉ QLVB | Cả hai bỏ sót | Chênh lệch có lợi cho Tìm nguồn khác |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 756 | 116 | 7 | 61 | +109 |
| 3 | 859 | 47 | 2 | 32 | +45 |
| 5 | 895 | 25 | 1 | 19 | +24 |

**Chênh lệch rõ nhất ở vị trí đầu.** Với năm gợi ý, Kho Tri Thức hơn 24 câu, tương đương 2,55 điểm phần trăm. Nếu mở thêm toàn bộ danh sách năm mục của QLVB sau khi xem năm gợi ý của ứng dụng, chỉ có thể tìm thêm **một** trong 20 câu còn trượt. Đó là `de-an-06-15`, đứng thứ năm bên QLVB. Tổng số câu tìm thấy khi xem cả hai danh sách là 921/940, người dùng có thể phải xem tới mười mục. Con số 921 tính trên hai danh sách gộp lại và chưa đạt được trong giới hạn năm mục.

| Nhóm có nguồn | Số câu | QLVB trong 5 mục | Tìm nguồn khác trong 5 mục | Chỉ Tìm nguồn khác | Chỉ QLVB |
| --- | ---: | ---: | ---: | ---: | ---: |
| WebFAQ | 540 | 503 | 523 | 20 | 0 |
| MLQA | 240 | 240 | 240 | 0 | 0 |
| Belebele | 130 | 129 | 130 | 1 | 0 |
| Đề án 06 Đồng Nai | 30 | 24 | 27 | 4 | 1 |

Riêng WebFAQ chiếm 20 trong 25 câu chỉ Kho Tri Thức tìm được và 17 trong 19 câu cả hai bỏ sót. Kho thử chứa các ghi chú ngắn từ nguồn công khai. Cần đo riêng trên tài liệu dài trước khi suy rộng kết quả sang công văn nhiều trang, bản quét hoặc phụ đề.

## Vì sao hai danh sách khác nhau?

Trong Kho Tri Thức, [cách tìm dựa trên QLVB](../../apps/backend/search/deep_qlvb.py) đã là một phần của nút **Tìm nguồn khác**. Ứng dụng dùng thêm một cách chia đoạn, so khớp từ khóa theo câu và chấm lại các cặp câu hỏi với ghi chú. [Xem cách chia đoạn, tạo và tra véc-tơ, xếp hạng và giới hạn với tệp đính kèm](../../docs/ARCHITECTURE_AND_DATA.md#71-ứng-dụng-tìm-theo-từ-và-theo-nghĩa-như-thế-nào).

Hai danh sách được tạo bằng hai quy trình hoàn chỉnh. Chênh lệch 24 câu chưa cho biết đóng góp riêng của kích thước đoạn, mô hình hay cách lưu véc-tơ.

## Thời gian đo ở những bước khác nhau

- [Phép đo QLVB ngày 29/11](../vietnamese-journeys/public-1000/KET_QUA.md) ghi nhận trung vị **75 ms** cho bước tính véc-tơ câu hỏi và truy vấn PostgreSQL khi đã nạp mô hình, chuẩn bị chỉ mục. Khâu chuẩn bị 2.008 đầu vào mất 404 giây.
- [Phép đo Kho Tri Thức ngày 19–20/12](README.md) ghi nhận trung vị **264 ms** cho tìm mặc định và **4,891 giây** cho lượt tìm sâu qua `SearchService`, gồm nhiều bước chọn và xếp lại tài liệu. Lượt đầu từ chỉ mục trống mất **11 phút 19 giây** trên 940 ghi chú. Chi phí này phụ thuộc vào số ghi chú chưa được chuẩn bị.
- Hai phép đo khác ngày và khác phạm vi. Chưa thể kết luận hệ thống nào nhanh hơn bao nhiêu lần khi người dùng làm cùng một việc. Cả hai chạy cục bộ, không mất phí API. Thời gian đọc và hiển thị trên trình duyệt chưa được tính.

## Nên cải thiện phần nào trước?

1. **Giúp người đọc biết vì sao một bài được gợi ý.** Thử hiển thị đoạn khớp và vị trí mở được, phân biệt bài có bằng chứng với bài chỉ liên quan. Đo số lần báo có bằng chứng sai trong 60 câu rút nguồn. Kiểm riêng 19 câu có đáp án “Không” để tránh lọc nhầm câu phủ định.
2. **Đo việc tìm trong tệp dài.** Tách các trường hợp thông tin chỉ nằm trong phần văn bản trích từ tệp. So sánh cách chia hiện tại với chia theo trang, tiêu đề hoặc mốc thời gian và giữ liên kết đến đúng phiên bản. Chấm riêng đúng tệp, đúng đoạn và thời gian mở đến đoạn.
3. **Tách thời gian tạo chỉ mục, tìm ứng viên và xếp lại.** Thử [chuẩn bị trước chỉ mục](../../docs/operations/LOCAL_SETUP.md) rồi đo sau khi thêm, sửa và xóa tài liệu. Chỉ thử thay cách lưu và tra véc-tơ nếu phép đo cho thấy đây là phần gây chậm. [Phép thử thư viện 10.000 mục](../library-10k/README.md) đo phân trang và truy vấn thư viện, chưa đo tìm sâu trên 10.000 ghi chú.

Các mục trên là hướng thử tiếp. Giữ nguyên tìm mặc định, không tự bật phân nhóm mới. Khi so phương án, ghi số câu tìm thêm, số câu từng đúng bị mất, số lượt gợi ý khi thiếu nguồn, thời gian trung vị và mốc 95%. Dùng thêm bộ chưa tham gia điều chỉnh thuật toán.

## Căn cứ và cách tính lại

Đối chiếu [kết quả QLVB ngày 29/11](../vietnamese-journeys/public-1000/positions.jsonl) với [lượt bấm ngoại tuyến đã lưu](../vietnamese-journeys/public-fusion/TIM_SAU_NGOAI_TUYEN.md) theo [mã câu và mã nguồn đúng](../vietnamese-journeys/public-1000/selection.jsonl). Cả hai dùng cùng mã kiểm tra kho. [Lần chạy G05 ngày 19–20/12](ket-qua-20261220.json) dùng mã tìm kiếm ở `dc9cdb4`, trùng thư mục tìm kiếm của [bản sau PR #116](https://github.com/cavoixanh638/kho-tri-thuc/tree/095a327d896645f461efc8a408e7ef3100c06836/apps/backend/search). Đối chiếu thêm với nhật ký G05 trên máy cho thấy cả 1.000 danh sách năm gợi ý trùng thứ tự bản đã lưu. Không chạy lại QLVB trong đợt này.

<details>
<summary>Tính lại từ bốn tệp kết quả và danh sách câu hỏi trong repo</summary>

Chạy đoạn Python 3 sau từ thư mục gốc, giữ chế độ kiểm tra mặc định. Không cần cài mô hình hay kết nối mạng. Ba dòng đầu lần lượt in số mục xem, tổng QLVB, tổng ứng dụng, số câu cả hai tìm được, chỉ ứng dụng tìm được, chỉ QLVB tìm được và cả hai bỏ sót.

```python
from pathlib import Path
import gzip, hashlib, json

root = Path("evals/vietnamese-journeys")
trial = root / "public-1000"
receipt = (root / "public-fusion/offline-button-1000.json.gz").read_bytes()
pages = json.loads(gzip.decompress(receipt))
quality = json.loads(Path("evals/deep-start/ket-qua-20261220.json").read_bytes())["quality"]
previous = json.loads((trial / "summary.json").read_bytes())
positions = (trial / "positions.jsonl").read_bytes()
assert hashlib.sha256(positions).hexdigest() == previous["sha256"]["positions"]
assert hashlib.sha256(receipt).hexdigest() == quality["published_receipt_sha256"]

def keyed(rows):
    index = {row["id"]: row for row in rows}
    assert len(index) == len(rows) == 1000
    return index

gold = keyed([json.loads(s) for s in (trial / "selection.jsonl").read_bytes().splitlines()])
old = keyed([json.loads(s) for s in positions.splitlines()])
app = keyed(pages["rows"])
assert gold.keys() == old.keys() == app.keys()
assert {r["corpus_sha256"] for r in old.values()} == {pages["corpus_sha256"]} == {quality["corpus_sha256"]}
present = {i for i in gold if gold[i]["kind"] != "withheld"}
absent = gold.keys() - present
docs = {gold[i]["reference_doc"] for i in present}
assert len(docs) == len(present) == 940 and len(absent) == 60
assert docs.isdisjoint(gold[i]["reference_doc"] for i in absent)
for i in gold:
    assert old[i]["default"] == app[i]["default"]
    for page in (old[i]["qlvb"], app[i]["button"], app[i]["default"]):
        assert len(set(page)) == len(page) <= 5 and set(page) <= docs

for k in (1, 3, 5):
    q = {i for i in present if gold[i]["reference_doc"] in old[i]["qlvb"][:k]}
    a = {i for i in present if gold[i]["reference_doc"] in app[i]["button"][:k]}
    assert len(a) == quality["arms"]["default"]["with_source_hits"][str(k)]
    print(k, len(q), len(a), len(a & q), len(a - q), len(q - a), len(present - a - q))
print("QLVB only at 5", [(i, old[i]["qlvb"].index(gold[i]["reference_doc"]) + 1) for i in sorted(q - a)])
for k in (1, 3, 5):
    print("default", k, sum(gold[i]["reference_doc"] in app[i]["default"][:k] for i in present))
for field in ("source", "kind"):
    for label in sorted({gold[i][field] for i in present}):
        group = {i for i in present if gold[i][field] == label}
        print(label, len(group), len(group & q), len(group & a), len(group & (a - q)), len(group & (q - a)))
for rows, field in ((old, "qlvb"), (app, "button"), (app, "default")):
    print(field, sum(bool(rows[i][field]) for i in absent))
```

</details>
