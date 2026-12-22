# Sơ đồ tài liệu — Kho Tri Thức

Trang điều hướng này chỉ **trỏ tới nguồn chuẩn**; không viết lại toàn bộ kế hoạch.

| Cần biết | Đọc tài liệu |
| --- | --- |
| **Giao việc song song ngày 15/12/2026** | **[Kế hoạch, 10 đề bài độc lập và bảng nghiệm thu](workstreams/parallel-20261215/README.md)** |
| Tìm theo trang, đề mục và thời gian | [Thử tệp và kiểm tra tìm mặc định](../evals/deep-start/TIM_THEO_TUNG_PHAN.md) · [Đo 10.000 véc-tơ](../evals/deep-scale/README.md) · [Cấu hình chạy nền](operations/LOCAL_SETUP.md#tính-trước-sau-khi-lưu) |
| Tìm nguồn khác và QLVB | [Tốc độ và cảnh báo khi chưa đủ căn cứ](../evals/deep-start/TOC_DO_VA_CANH_BAO.md) · [Độ chính xác khi tìm nguồn, ưu điểm và hạn chế](../evals/deep-start/DOI_CHIEU_QLVB.md) · [Cách chia đoạn, tạo và tra véc-tơ](ARCHITECTURE_AND_DATA.md#71-ứng-dụng-tìm-theo-từ-và-theo-nghĩa-như-thế-nào) |
| Kết quả G04, G05, G06, G08 và G09 | [Thư viện 10.000 mục, tìm sâu, trình xem, phân nhóm và tệp đổi phiên bản](workstreams/parallel-20261215/ket-qua/G04-G05-G06-G08-G09.md) |
| Kết quả G01, G02, G03 và G07 | [Gửi tệp, lịch sử, không gian làm việc và quyền Drive](workstreams/parallel-20261215/ket-qua/G01-G02-G03-G07.md) |
| Mục tiêu, phạm vi MVP, lựa chọn đã chốt | [MASTER_PLAN.md](MASTER_PLAN.md) |
| **Tiếp nhận URL/ghi chú, lịch sử bất biến, tự phân nhóm và mục liên quan** | **[CAPTURE_AND_ORGANIZE.md](CAPTURE_AND_ORGANIZE.md)** |
| Mô hình dữ liệu, Drive/PostgreSQL/API/search, cách mở rộng | [ARCHITECTURE_AND_DATA.md](ARCHITECTURE_AND_DATA.md) |
| KT-xxx, phụ thuộc, điều kiện PASS và U01–U23 | [ROADMAP_AND_TESTS.md](ROADMAP_AND_TESTS.md) |
| **Giao AI sau nghiên cứu 17 ứng dụng (KT-114–KT-130), ranh giới file, prompt ngắn** | **[workstreams/notes-ux-20261120/INDEX.md](workstreams/notes-ux-20261120/INDEX.md)** |
| **Nguồn thẩm định và các sửa sai của G00** | [PR #47 — báo cáo thẩm định và tổng hợp, chưa merge](https://github.com/cavoixanh638/kho-tri-thuc/pull/47) |
| **Trạng thái hiện tại, test thực sự chạy, blocker, việc kế tiếp** | [CURRENT_STATE.md](CURRENT_STATE.md) |
| **Quy tắc đặt file và ranh giới Git/Drive/PostgreSQL/cache** | [REPOSITORY_LAYOUT.md](REPOSITORY_LAYOUT.md) |
| Cây thư viện, bài văn bản, nguồn minh họa và chép lời Windows | [operations/KNOWLEDGE_TREE.md](operations/KNOWLEDGE_TREE.md) |
| Quy tắc và thứ tự đọc cho Codex/AI | [../AGENTS.md](../AGENTS.md) |
| Tổng quan cho người dùng | [../README.md](../README.md) |

**Bổ sung G00 — còn thiếu UX theo Obsidian:** [KT-122 thư mục + ghi chú chung cây](workstreams/notes-ux-20261120/KT-122-FOLDER-EXPLORER.md), [KT-123 bài cha–con](workstreams/notes-ux-20261120/KT-123-NOTE-HIERARCHY.md), đọc cả [PR #57](https://github.com/cavoixanh638/kho-tri-thuc/pull/57) (chưa merge). Không tuyên bố hai chức năng đã có chỉ vì database lưu Topic.parent hoặc PR57 có RelatedItems.

**G00 kiểm toán toàn bộ lần ba (38 nhóm năng lực):** [feature traceability](workstreams/notes-ux-20261120/G00-FEATURE-TRACEABILITY.md), [tasks KT-124–KT-130](workstreams/notes-ux-20261120/INDEX.md). Báo cáo 17 sản phẩm không được tính là các tính năng đã code; danh mục nghiên cứu hoãn có lý do tại KT-130.

## Đọc nhanh cho người mới hoặc AI

1. Đọc `../README.md` và `../AGENTS.md`.
2. Đọc `CURRENT_STATE.md` để không lẫn kế hoạch với kết quả chạy thật.
3. Đọc `MASTER_PLAN.md`, **`CAPTURE_AND_ORGANIZE.md`** khi làm tiếp nhận/phân nhóm/tương tự, rồi phần liên quan của `ARCHITECTURE_AND_DATA.md`.
4. Trước khi tạo/move file, đọc `REPOSITORY_LAYOUT.md`.
5. Nhận đúng task và kiểm tiêu chí tại `ROADMAP_AND_TESTS.md`; với KT-114–130, đi qua `workstreams/notes-ux-20261120/INDEX.md` và file task, đối chiếu code/test mới nhất. Mỗi AI ghi kết quả trong PR; G00 cập nhật `CURRENT_STATE.md` sau review/merge để tránh xung đột.

## Tài liệu vận hành và các loại bằng chứng

- [Cập nhật và khởi động lại trên Windows](operations/WINDOWS_SETUP.md) hướng dẫn kiểm tra máy chủ, tiến trình xử lý nền và kết nối Drive. Xem [hiện trạng](CURRENT_STATE.md) để biết phiên bản đã chạy trên máy.
- [operations/LOCAL_SETUP.md](operations/LOCAL_SETUP.md) **đã có** từ KT-001; chỉ dùng các lệnh đã kiểm theo môi trường, đối chiếu với CURRENT_STATE trước khi chạy.
- [operations/BACKUP_RESTORE.md](operations/BACKUP_RESTORE.md) **đã có** sau KT-008; kết quả chạy/giới hạn nằm trong CURRENT_STATE và `operations/*results.json`, không coi mọi môi trường đều khôi phục được.
- `FEATURE_MAP.md`/`REPO_MAP.md`: chỉ khi mã nguồn đã đủ lớn khiến việc truy trách nhiệm khó; không tạo file trống.
- `evals/`: chỉ khi thực sự có tập mẫu/runner/báo cáo chất lượng, phân biệt với `tests/`.

**Quy tắc của QLVB được kế thừa:** hiện trạng không thay thế kế hoạch, nghiên cứu không tự trở thành quyết định, mã nguồn trong Git không chứng minh runtime đã chạy; một sự thật chỉ có một nơi chuẩn.
