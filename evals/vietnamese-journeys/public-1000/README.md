# 1.000 câu hỏi tiếng Việt có nguồn để thử Kho Tri Thức

Bộ này bổ sung 1.000 câu ngoài [604 câu đã đo trước đó](../public-web/README.md). Mỗi câu có đáp án do nguồn công bố, bản văn dùng để đối chiếu và vị trí để mở lại đúng bản ghi. [Kết quả tìm kiếm](KET_QUA.md)

| Nguồn công bố | Số câu | Có thể đối chiếu ở đâu? |
| --- | ---: | --- |
| WebFAQ | 540 | Mỗi bản ghi giữ URL của trang hỏi đáp, mã gốc và số dòng trong [bản lưu tiếng Việt của nhóm WebFAQ](https://huggingface.co/datasets/PaDaS-Lab/webfaq/tree/692dd5d911a9f0172215e82e5fa1fb1fc2cc9c6e/data). |
| MLQA | 300 | Câu hỏi được dịch sang tiếng Việt. Nhóm nghiên cứu đánh dấu đáp án trong đoạn Wikipedia tiếng Việt. Có tên tệp, mã câu và vị trí bắt đầu của đáp án trong đoạn. [Bản phát hành MLQA](https://github.com/facebookresearch/MLQA) |
| Belebele | 130 | Bản tiếng Việt có đoạn đọc, câu hỏi, bốn lựa chọn và số thứ tự của đáp án đúng. [Bản phát hành Belebele](https://github.com/facebookresearch/belebele) |
| Sở Công Thương Đồng Nai | 30 | Mỗi câu giữ số mục trong bài hỏi đáp Đề án 06, đăng ngày 14/12/2023. Bản in đánh số từ 1 đến 50 và bỏ qua số 20. [Bài hỏi đáp của Sở](https://sct.dongnai.gov.vn/vi/news/De-an-06/de-an-06-cua-chinh-phu-tuyen-truyen-va-pho-bien-phap-luat-50-cau-hoi-thuong-gap-ve-de-an-06-cua-thu-tuong-chinh-phu-6051.html) |

## Một câu được chấm như thế nào?

Người tìm gõ nguyên câu hỏi. Kho có **940 ghi chú**, mỗi ghi chú là một đoạn hoặc một câu trả lời của nguồn. Với Belebele, bốn lựa chọn có trong phiếu đối chiếu. App chỉ nhận câu hỏi. Mỗi câu đạt khi ghi chú mà tác giả dùng để ra đáp án nằm trong các mục đang xem. Một tài liệu khác có thể cũng đủ để trả lời. Tỷ lệ tìm được ghi chú và việc người đọc tự trả lời được là hai phép đo riêng.

**60 câu còn lại** vẫn có đáp án trong MLQA. Khi tạo kho thử, chương trình để riêng đoạn chứa đáp án của từng câu. Nó cũng kiểm tra tất cả đáp án gốc của 60 câu này, sau khi bỏ dấu và dấu câu, để chắc rằng các cụm đó không xuất hiện trong những ghi chú khác. Nhóm này đo tần suất app vẫn đưa ra gợi ý. Muốn kết luận từng gợi ý có vô ích hay không, cần đọc nội dung vì một cách diễn đạt khác vẫn có thể đúng.

## Cách chọn mẫu

- WebFAQ có năm nhóm, mỗi nhóm 108 câu. Các nhóm gồm giáo dục, du lịch, công nghệ và điện tử, dịch vụ, đời sống. Mỗi tên miền đóng góp tối đa 18 câu, mỗi trang tối đa hai câu. Nhóm được xác định theo lĩnh vực của website. Nội dung mẫu phản ánh thời điểm bản lưu web được thu thập.
- MLQA ưu tiên câu đủ dài có nhắc chủ đề của bài và không chứa sẵn đáp án. Với Belebele, bước đọc lọc giữ các câu có chủ thể để người đọc biết đang tra gì. Trước khi chấm, các câu dịch hỏng, thiếu đối tượng và những cặp hỏi – đáp mâu thuẫn nhận ra khi đối chiếu được loại khỏi danh sách ứng viên. Phần văn của câu được giữ nguyên. [Các mã đã soát](language-review.json)
- Chương trình bỏ câu trùng khi so sánh không phân biệt hoa, dấu tiếng Việt hay dấu câu. Với câu gần giống, chương trình so các cụm ba từ liên tiếp và bỏ câu khi số cụm chung đạt ít nhất 75% số cụm khác nhau của hai câu. Phép kiểm áp dụng giữa các câu mới và với cả 604 câu cũ. Mỗi đoạn được dùng làm nguồn cho tối đa một câu mới.
- Thứ tự lấy mẫu được ấn định trước khi chạy tìm kiếm. Với câu hỏi Có/Không, nhãn chỉ được ghi khi lời đáp xác nhận trực tiếp hoặc phủ định trực tiếp. Câu trả lời đầy đủ đi kèm cả điều kiện và ngoại lệ của nơi công bố. Các câu còn lại thuộc nhóm tra cứu.

Một lượt kiểm độc lập đã đọc lại đủ 1.000 bản ghi trong bốn tệp gốc. Có 1.000 câu khác nhau sau chuẩn hóa và không câu nào trùng với 604 câu trước. Trong hai câu về thủ tục của Đồng Nai (mục 16 và 23), phần trả lời của cơ quan mở đầu bằng cụm từ lặp lại câu hỏi. Cả hai được giữ đúng như trang đã đăng. Bộ cuối có **35 câu Có, 19 câu Không, 886 câu tra cứu và 60 câu được giữ nguồn ở ngoài kho**.

Mẫu dành cho việc so sánh các cách tìm ngay trên cùng câu hỏi. Việc chia đều năm lĩnh vực, ưu tiên câu có chủ thể và chủ động rút 60 tài liệu ảnh hưởng đến tỷ lệ chung. Tỷ lệ này chưa cho biết người dùng sẽ thành công bao nhiêu lần trong kho cá nhân của họ.

## Dựng lại bộ câu hỏi

Dùng Python 3.11 trở lên, chạy từ thư mục gốc của repo. Dữ liệu WebFAQ tiếng Việt khoảng 984 MB. Nếu đã dựng bộ 604, chỉ cần dùng lại tệp `corpus.json` của bộ đó ở lệnh thứ hai.

```powershell
python evals/vietnamese-journeys/public-web/build.py --download --raw-dir tmp/public-vi/input --out tmp/public-vi/corpus.json
python evals/vietnamese-journeys/public-1000/build.py --download --raw-dir tmp/public-1000/input --previous-corpus tmp/public-vi/corpus.json --out tmp/public-1000/corpus.json
python evals/vietnamese-journeys/quote-evidence/run.py --public-corpus tmp/public-1000/corpus.json --validate
python evals/vietnamese-journeys/public-1000/score.py --corpus tmp/public-1000/corpus.json --positions evals/vietnamese-journeys/public-1000/positions.jsonl --out tmp/public-1000/summary.json
python evals/vietnamese-journeys/public-1000/catalog.py --corpus tmp/public-1000/corpus.json --positions evals/vietnamese-journeys/public-1000/positions.jsonl --out tmp/public-1000/bo-1000-cau-hoi.html
```

Mở `bo-1000-cau-hoi.html` để tra bằng tiếng Việt có dấu hoặc không dấu. Mỗi mục có câu hỏi, lời đáp đầy đủ, đoạn gốc và các tài liệu được từng cách tìm đưa ra. Có thể dựng trang này trước khi đo bằng cách bỏ tham số `--positions`. Có thể gọi lại app bằng chế độ `control` như trong [hướng dẫn tạo cơ sở dữ liệu thử](../quote-evidence/LOCAL_SETUP.md), rồi truyền bộ 1.000 câu cho `--public-corpus`.

Tệp kho dựng lại phải có SHA-256 `55e801155d4da1c525283921560ba8d85237259a58c78ad3b98245353ec042ec`. Phép đo xếp hạng chỉ đọc câu hỏi và 940 ghi chú trong kho. Mã đáp án, lựa chọn và 60 đoạn giữ riêng phục vụ khâu đối chiếu.

Chương trình kiểm SHA-256 của từng tệp tải về. Riêng bản in Đồng Nai, hai dòng của mẫu trang thay đổi theo từng lần truy cập (thời điểm dựng HTML và mã dùng cho lịch chạy của website) được bỏ trước khi kiểm. Danh sách cố định [selection.jsonl](selection.jsonl) chứa mã, vị trí, mã kiểm cho nội dung và chỉ dẫn có đưa đoạn vào kho. Bản hỏi đáp đầy đủ được dựng từ nguồn trên máy người chạy. [Điều khoản và phạm vi WebFAQ](https://huggingface.co/datasets/PaDaS-Lab/webfaq) · [Giấy phép MLQA](https://github.com/facebookresearch/MLQA#license) · [Giấy phép Belebele](https://github.com/facebookresearch/belebele/blob/main/LICENSE_CC-BY-SA4.0)
