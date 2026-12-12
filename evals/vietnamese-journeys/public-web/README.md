# 604 câu hỏi tiếng Việt có nguồn công khai

Bộ này dùng để đo xem Kho Tri Thức có giúp người dùng tìm lại tài liệu chứa câu trả lời trong năm kết quả đầu hay không. Mỗi câu giữ cách viết trong nguồn. Danh sách đã chốt trước khi chạy tìm kiếm. [Kết quả trên bộ mới](KET_QUA.md) · [Danh sách mã câu và nhóm kiểm thử](selection.json)

| Nguồn | Số câu | Nội dung |
| --- | ---: | --- |
| [ViRHE4QA, nhóm tác giả](https://github.com/DoPhamPhucTinh/R2GQA) | 300 | Câu về quy định đại học. Đối chiếu với đoạn quy định trong bộ dữ liệu của nhóm tác giả. |
| [ViRe4MRC, nhóm tác giả](https://github.com/DoPhamPhucTinh/ViRe4MRC) | 96 | Câu đọc hiểu bài nhận xét về quán ăn và điện thoại. Đáp án phản ánh trải nghiệm của người viết bài. |
| [XQuAD tiếng Việt, Google DeepMind](https://github.com/google-deepmind/xquad) | 200 | Câu kiến thức phổ thông, trích từ bản dịch tiếng Việt do người dịch chuyên nghiệp thực hiện. |
| [Các trang hỏi đáp của đơn vị cung cấp dịch vụ](faq.json) | 8 | Câu thường gặp của thư viện, trường đại học, Vietnam Airlines, MoMo và Bưu điện Đồng Nai. |

Ba bộ dữ liệu nghiên cứu đóng góp 596 câu được biên soạn cho bài toán hỏi đáp hoặc đọc hiểu. Tám câu còn lại lấy từ các trang hỏi đáp phục vụ người dùng. Với tám câu này, phần ghi chú và đáp án đối chiếu là bản tóm tắt tiếng Việt từ trang gốc. Người đọc có thể mở đường dẫn ghi bên cạnh từng câu. [ViRHE4QA](https://doi.org/10.1007/s10506-025-09457-7) · [Bài báo ViRe4MRC](https://aclanthology.org/2023.paclic-1.3/) · [Bài báo XQuAD](https://aclanthology.org/2020.acl-main.421/)

## Kho có những gì?

Trong 604 câu khác nhau, 568 câu có tài liệu đối chiếu trong 451 ghi chú đã đưa vào kho. Trong đó có 520 câu tra cứu, 19 câu có căn cứ trả lời **Có** và 29 câu có căn cứ trả lời **Không**. Với câu có đáp án **Không**, tìm được ghi chú nêu điều kiện, giới hạn hoặc lệnh cấm được tính là tìm đúng nguồn.

Cả 36 câu còn lại đều có đáp án ở nguồn công khai. Khi lập kho thử, người làm phép đo chủ động giữ lại 36 đoạn đó ở ngoài kho. Đoạn gốc và chuỗi đáp án đầy đủ đều vắng mặt trong phần được tìm kiếm. Phép đo đếm số lần hệ thống vẫn đưa ra tài liệu ở nhóm này. Một kết quả cùng chủ đề có thể giúp người dùng tìm tiếp nhưng chưa đủ để khẳng định đáp án.

| Nhóm | Tra cứu | Có | Không | Đã bỏ tài liệu | Tổng |
| --- | ---: | ---: | ---: | ---: | ---: |
| 120 câu | 107 | 2 | 5 | 6 | 120 |
| 400 câu | 370 | 4 | 10 | 16 | 400 |
| 48 câu | 43 | 1 | 2 | 2 | 48 |
| 36 câu đối chiếu | 0 | 12 | 12 | 12 | 36 |

Đã đối chiếu cả 604 câu mới với cả 604 câu cũ sau khi bỏ dấu, dấu câu và khác biệt chữ hoa. Hai bộ không có câu nào trùng nhau. Trong bộ mới, cả 604 câu vẫn khác nhau sau bước này. Không câu hỏi nào xuất hiện nguyên văn trong phần được lập chỉ mục. Trong 96 câu về bài nhận xét, 93 câu nói về đồ ăn và 3 câu nói về điện thoại.

Các nhóm có thể hỏi về cùng một chủ đề, nhưng một đoạn đối chiếu chỉ thuộc một nhóm. Cả bốn nhóm cùng tìm trong một kho và mỗi câu có tối đa một ghi chú do nguồn gốc chỉ định. Nếu một ghi chú khác cũng diễn đạt được đáp án, điểm theo mã tài liệu có thể thấp hơn trải nghiệm của người đọc. Ngược lại, việc ghi chú đúng xuất hiện trong năm mục đầu chưa cho biết người dùng có nhận ra nó hay mất bao lâu để đọc. Bộ câu hỏi chủ yếu đo khả năng tra cứu. Nó chưa đại diện cho tần suất tìm theo trí nhớ trong kho ghi chú cá nhân.

## Tạo lại bộ câu hỏi

Dùng Python 3.11 trở lên. Chạy từ gốc repo để tải đúng ba bản phát hành và tạo kho thử trong thư mục cục bộ được Git bỏ qua.

```powershell
python evals/vietnamese-journeys/public-web/build.py --download --raw-dir tmp/public-vi/input --out tmp/public-vi/corpus.json
python evals/vietnamese-journeys/public-web/make_catalog.py --corpus tmp/public-vi/corpus.json --positions evals/vietnamese-journeys/public-web/positions.jsonl --out tmp/public-vi/bo-cau-hoi.html
```

Nếu đã tải dữ liệu, có thể bỏ tùy chọn `--download`. Trình tạo kiểm mã SHA-256, đối chiếu 604 mã với nguồn, kiểm phần dẫn có trong đoạn gốc, phát hiện câu trùng và kiểm tra việc bỏ tài liệu. Trong kết quả, từng câu có URL, tên tệp và dòng bảng tính hoặc vị trí trong XQuAD. Mã SHA-256 của tệp kho chuẩn là `feb9dca5b9f0ce1b8cdd26784f3acacb4f6d34fab1f3372cbfaede92c7eec301`.

Mở tệp `bo-cau-hoi.html` vừa tạo để tra theo từ khóa và lọc theo nhóm. Ở mỗi câu, chọn **Xem tài liệu mà ứng dụng đã tìm** để xem thứ tự, tiêu đề và nội dung ghi chú của từng cách tìm. Phần đáp án có căn cứ và liên kết tới nguồn gốc. Có thể kiểm lại toàn bộ mã câu, danh sách kết quả và các con số trong báo cáo bằng hai lệnh sau.

```powershell
python evals/vietnamese-journeys/quote-evidence/run.py --public-corpus tmp/public-vi/corpus.json --validate
python evals/vietnamese-journeys/public-web/score.py --corpus tmp/public-vi/corpus.json --out tmp/public-vi/summary.json
```

Để gọi lại ứng dụng, chuẩn bị PostgreSQL chuyên dùng cho kiểm thử và mô hình BGE theo [hướng dẫn chạy cục bộ](../quote-evidence/LOCAL_SETUP.md). Với `--public-corpus`, mỗi nhóm đều tìm trong kho chung và mỗi trang có 25 kết quả như giao diện app. Ví dụ chạy trên PowerShell với biến `SEARCH_BGE_MODEL_DIR` đã trỏ tới bộ mô hình.

```powershell
$env:KT_EVAL_ALLOW_DISPOSABLE = '1'
python evals/vietnamese-journeys/quote-evidence/run.py --public-corpus tmp/public-vi/corpus.json --mode control --bge "$env:SEARCH_BGE_MODEL_DIR" --output tmp/public-vi/app.jsonl
```

Chế độ `feature` dùng thêm bộ đọc Qwen cục bộ. Truyền địa chỉ, tên và phiên bản của mô hình như trong [hướng dẫn bộ đọc](../quote-evidence/REPLAY.md). Tệp [positions.jsonl](positions.jsonl) ghi thứ tự tối đa năm mã ghi chú mỗi cách tìm. Có thể chấm lại cả phương án bổ sung nguồn từ QLVB bằng tệp này.

Danh sách mã câu, chương trình tạo bộ thử và số liệu được lưu trong repo. Bản văn của hai bộ dữ liệu nghiên cứu được dựng cục bộ theo điều kiện sử dụng mà tác giả công bố. XQuAD do Mikel Artetxe, Sebastian Ruder và Dani Yogatama công bố dựa trên SQuAD, theo giấy phép CC BY-SA 4.0. [Điều kiện ViRHE4QA](https://github.com/DoPhamPhucTinh/R2GQA) · [Điều kiện ViRe4MRC](https://github.com/DoPhamPhucTinh/ViRe4MRC) · [Giấy phép XQuAD](https://creativecommons.org/licenses/by-sa/4.0/)
