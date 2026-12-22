# KIẾN TRÚC, DỮ LIỆU VÀ LỘ TRÌNH NÂNG CẤP — V4.7 (CAPTURE VÀ TỰ TỔ CHỨC)

## Bổ sung ngày 19/11/2026 — văn bản là nội dung tri thức chính

### Cây thư viện và text từ nguồn

Dùng quan hệ `Topic.parent` hiện có làm cây kho con/lĩnh vực/bộ sách/sách/chương/
nhánh, thêm `node_kind` và `sort_order`; không tạo một bảng riêng cho mỗi tầng.
API cây kiểm owner, cycle, trùng tên cùng cha và độ sâu tối đa 64 để tránh vòng
lặp/dữ liệu không hữu hạn. Nhánh cha lọc được toàn bộ bài trong nhánh con, count
theo Item không trùng; ItemTopic many-to-many để một bài có nhiều đường dẫn.
Project/Tag vẫn là chiều tổ chức bổ sung. Đổi tên/chuyển nhánh làm stale các bản
xuất liên quan, giữ Item và Drive ID. Manifest backup v3 giữ loại/thứ tự nhánh,
vẫn đọc/restore projection v1/v2; rollback schema cần backup và dữ liệu tương ứng.

`ReadKnowledgeService` ưu tiên bài biên soạn, sau đó transcript/phụ đề hiện hành,
rồi text nguồn khác. Nội dung nguồn có provenance không ghi đè bài người dùng.
Gắn URL vào cùng Item tạo CaptureEvent mới sau commit và job trích nguồn; retry
giữ Event cũ. Nguồn đã thuộc bài khác không âm thầm di chuyển/nhân bản.
Chỉ số tương tác bị bỏ khi thu thập title/description/metadata/text nguồn; không
xóa ghi chú gốc do người dùng viết hoặc media gốc. Không thu raw HTML lâu dài.

ASR: đã đối chiếu [faster-whisper](https://github.com/SYSTRAN/faster-whisper),
[OpenAI Whisper](https://github.com/openai/whisper) và [whisper.cpp](https://github.com/ggml-org/whisper.cpp).
Chọn faster-whisper 1.2.1 / CTranslate2 CPU int8 cho Windows Python hiện có,
tránh thêm PyTorch và toolchain C++ cho bản đầu. Các lựa chọn đều local, không
có phí API, thay adapter được; package MIT, model public có revision/hash riêng.
Model tải một lần vào runtime ngoài Git, inference offline trong child không
credential, timeout 420s, tối đa media 128MiB/10 phút, 1000 đoạn/100k ký tự.
Job lease-fenced, kiểm hash nguồn, timed transcript vào DerivedContent có version,
không tự dịch hay suy thao tác không được nói. UI gắn nhãn tự động/cần rà soát,
video mở từ liên kết minh họa; không cam kết độ chính xác mọi ngôn ngữ/video.

- `Item.note` là văn bản/Markdown do người dùng biên soạn, giữ nguyên nội dung
  khi lưu; UI gọi là **Tri thức**. Không tạo Asset giả cho bài văn bản thuần.
- `DerivedContent` giữ phần trích xuất có provenance/version, đọc được trong
  cùng mục. Không tự ghi đè bài biên soạn bằng nội dung trích xuất hay AI.
- Source/Asset/StorageLocation giữ nguồn và media minh họa; xuất hiện sau phần
  văn bản. `KnowledgeExport` là bản chiếu lên Drive của cùng Item, không nhập
  ngược bản xuất của chính nó thành Item mới để tránh vòng lặp và nhân bản.
- Nhận Markdown bằng ô nhập văn bản hoặc tệp `.md`/`.markdown` UTF-8. Cả note
  và text trích từ tệp đi vào SearchService/OrganizationService hiện có.
- Đã so ba lựa chọn renderer: [react-markdown](https://github.com/remarkjs/react-markdown)
  tạo React elements, phù hợp stack và mặc định không dùng innerHTML;
  [Marked](https://marked.js.org/) tạo HTML, cần thêm sanitizer;
  [markdown-it](https://github.com/markdown-it/markdown-it) cũng cần bước nối HTML
  vào React. Chọn react-markdown 10.1.0 + remark-gfm 4.0.1, MIT, không thêm dịch vụ
  hay chi phí mạng, có thể thay renderer mà không đổi dữ liệu. Khóa dependency,
  bỏ HTML nguồn, chỉ cho URL HTTP(S); ảnh Markdown mở qua liên kết do người dùng
  bấm, media đã lưu tiếp tục dùng preview riêng. Kiểm XSS và markup bằng UI test.

**Ngày:** 18/11/2026 · **Dựa trên:** `MASTER_PLAN.md` v4.7 · **Đối tượng:** một người dùng lúc đầu, Google Drive là kho file chính; phát triển thêm tính năng AI và có thể nhiều dữ liệu/worker về sau.  
**Trạng thái:** quyết định thiết kế, **chưa triển khai hoặc benchmark** tại baseline 18/11/2026. Trạng thái thực tế sau này xem [CURRENT_STATE.md](CURRENT_STATE.md); cách bố trí tệp và ranh giới Git/Drive/runtime xem [REPOSITORY_LAYOUT.md](REPOSITORY_LAYOUT.md). Mọi số liệu hiệu năng và điều kiện nâng cấp dưới đây là mục tiêu/trigger để đo, không phải kết quả đo.

## 1. Quyết định về mức độ thiết kế

### 1.1. Quy tắc cân bằng

- **Thiết kế ngay**: định danh, model dữ liệu, hợp đồng API, ranh giới đọc/ghi Drive, bản gốc vs dữ liệu trích xuất vs chỉnh sửa người dùng, giao diện tìm kiếm, idempotent job, backup/restore.
- **Lập trình ngay**: một Django monolith, PostgreSQL một máy, một worker, một Drive adapter, thư viện PWA, tìm kiếm từ khóa, trích xuất nhẹ.
- **Chưa lập trình**: B2/R2 adapters, bảng embeddings, OCR/ASR, Redis, Procrastinate, MCP server, hệ thống đa người dùng đầy đủ, streaming/CDN, OCR/Playwright workers, microservices.
- **Không bảo đảm bằng suy đoán**: quota Drive, video từ cloud IP, Share Target Android, chất lượng AI tiếng Việt, khả năng ChatGPT đọc từng định dạng file. Đều có test gate.

### 1.2. Bảng quyết định đã đối chiếu phương án thay thế

| Phần | Lựa chọn | 2–3 phương án khác | Lý do phù hợp hiện tại **và** tương lai |
| --- | --- | --- | --- |
| Kho file | **Google Drive/My Drive** | Backblaze B2, Cloudflare R2, Dropbox | Người dùng đã có 500 GB và quen thao tác Drive; lưu file gốc trực tiếp, ChatGPT có app Drive. Thêm nhà cung cấp sau qua adapter, không ép mua B2/R2 |
| Drive integration | **Drive API v3 + OAuth `drive.file`** | rclone, Apps Script, service account | Ghi chính xác file ID/metadata, resumable upload, đọc/xác minh khi có lỗi; Apps Script không chạy yt-dlp, rclone dùng tốt cho backup, service account không sở hữu quota My Drive cá nhân |
| CSDL chính | **PostgreSQL local container — ĐÃ CHỐT** | SQLite + FTS5, Supabase Postgres, Google Sheets | Người dùng chọn PostgreSQL. Dùng cùng một CSDL cho local/prod, search và worker, tránh migration SQLite→PostgreSQL; không cần managed DB riêng |
| Backend | **Django 5.2 LTS + Django Ninja** | Django 6.1 + Ninja, FastAPI, Django + DRF | LTS hỗ trợ tới 04/2028, auth/admin/migrations sẵn, Ninja có OpenAPI; thuận đường lên Django 6.2 LTS. FastAPI mạnh nhưng thêm bộ phận auth/admin/ORM; DRF nặng hơn cho API nhỏ |
| Frontend | **React + TypeScript + Vite** | Django + HTMX, Vue 3, SvelteKit | Lọc nhiều điều kiện, upload/preview, PWA responsive; static deploy và API độc lập cho Android native sau. Không cần Next SSR hoặc server Node production |
| UI | **Mantine** | shadcn/ui, MUI, Ant Design | Nhiều biểu mẫu/multiselect/date/filter sẵn, giúp Codex ra UI nhanh. Không trộn hai UI framework khi chưa có lý do |
| Search | **Hai nhóm GIN index riêng cho `Item` và `DerivedContent`** qua `SearchService`, dùng `kt_vi`/unaccent/pg_trgm | Một `Item.search_vector` tổng hợp; Typesense; Meilisearch | Không lập expression index xuyên bảng; tách metadata và văn bản dài để tránh xây lại vector khi sửa note, giữ locator trích xuất và mở đường OCR/ASR |
| Queue | **PostgreSQL `jobs` + 1 worker** | Procrastinate, Chancy, Celery+Redis | Vẫn gọn khi ít tác vụ; bảng job có lease/retry/idempotency, về sau worker tăng được. Không viết framework queue chung đa năng; nếu vượt khả năng, thay worker adapter |
| AI phân loại | **Rule-based + `ClassifierPort`**, provider sau benchmark | Gemini Flash-Lite, OpenAI model nhỏ, model local | Không khóa nhãn đã chốt với output AI; thay model/prompt mà không xáo dữ liệu |
| Parsing/thumbnail PDF | **`pypdfium2` render thumbnail PDF, `pypdf` baseline text extraction**; python-docx, openpyxl, Trafilatura | PyMuPDF, Docling, LibreOffice/Crawl4AI | `pypdf` không render PDF; KT-102 so 3 thư viện pypdf/pypdfium2/PyMuPDF trên tiếng Việt và giấy phép trước khi chọn extractor chữ chính |
| Video | **yt-dlp + ffprobe/FFmpeg** | Cobalt, gallery-dl, Streamlink | Đã có benchmark tương đối, xử lý nhiều nguồn, fallback link-only; giao downloader qua interface để không phụ thuộc một extractor |
| Auth app | **Django Auth một account + HTTPS** | Google login/OIDC, Auth0, Keycloak | Không cần đa role, dịch vụ identity; chỉ giữ token Drive phía backend, chuẩn bị `owner_id` nếu về sau nhiều user |
| ChatGPT | **Thử Google Drive app + bản xuất tri thức từ PostgreSQL** | MCP custom, gửi file bằng tay, GPT Actions | Connector không thấy PostgreSQL; pilot per-item text/Google Docs/TXT/Markdown đồng bộ theo phiên bản. Nếu không đọc được ổn định thì dùng MCP read-only, không giả định 100% |
| Triển khai | **Docker Compose một máy**: Django/API, Postgres, worker, HTTPS/static | systemd+venv, Railway/Render, Kubernetes | Có thể clone/chạy ở Windows qua Docker và chuyển VPS ít sửa; số dịch vụ tối thiểu. Không cần k8s |
| Backup | **pg_dump + export JSON/manifest + bản sao ngoài Drive** | snapshot máy chủ, R2/S3, Google Takeout | Phục hồi được metadata lẫn mapping Drive file; mất một máy chủ vẫn restore được. Không cần multi-cloud đồng bộ mọi media v1 |

**Tiêu chí đánh giá:** mức phù hợp 30%, đơn giản/bảo trì 25%, chi phí 20%, độ tin cậy 15%, chuyển đổi 10%. Trọng số chỉ là cách tranh luận, không tạo điểm số ảo.

### 1.3. Vì sao không giữ SQLite cho dữ liệu thật?

SQLite là lựa chọn hợp lý cho một prototype không cần server. Nhưng khi đã có **tác vụ tải/upload chạy nền, người dùng sửa phân nhóm, tìm kiếm trong extracted content, cần khả năng AI vector/MCP và kế hoạch sử dụng lâu dài**, việc đổi database sau đó có thể khiến phải chuyển FTS5, schema, job SQL, indexes và các test. Django cũng ghi rõ SQLite production có giới hạn migration/concurrency, và khuyến nghị PostgreSQL. Một container PostgreSQL dùng chung Docker Compose là **đầu tư kỹ thuật nhỏ nhưng giảm đáng kể chi phí đổi sau**.

**Không đồng nghĩa** phải cài Redis, Elasticsearch, pgvector hoặc Kubernetes. **Quyết định PostgreSQL đã được người dùng chốt cho cả local dev lẫn production.** Không triển khai SQLite làm DB thay thế, không có hai schema/backend song song.

## 2. Sơ đồ hệ thống

```text
PWA React (Android + Windows)
      |
      v
HTTPS / static + /api/v1/
      |
Django 5.2 LTS + Ninja
    +-- Auth / Items / Groups / Projects
    +-- CaptureService -> CaptureEvent -> Item/Source + JobRepository
    +-- IngestionService -> JobRepository
    +-- LibraryService -> Item, Source, Asset
    +-- SearchService -> Postgres full-text/trigram
    +-- StoragePort -> DriveStorage (OAuth drive.file)
    +-- ExtractionService -> DerivedContent (versioned)
    +-- ClassificationPort -> rules / AI provider
    +-- OrganizationService -> existing Topic/Project/Tag and RelatedItem
    +-- KnowledgeExportService -> Drive knowledge index (P1, pilot)
      |
PostgreSQL (metadata, relations, statuses, extracted text, versioned exports)
      |
One background worker (same Django source)
   yt-dlp / ffprobe -> temp file -> Drive upload -> verify
   PDF/DOCX/XLSX/HTML/subtitles -> extracted text -> index
      |
Backup: pg_dump + portable JSON/manifest -> Drive + PC copy

Future adapter only:
  StoragePort -> B2 / R2
  SearchService -> pgvector / search engine
  ReadKnowledgeService -> MCP read-only
  ProcessingPort -> OCR / ASR / vision workers
```

Frontend không chứa Google token. Dùng HTTP API có version và Django services; không gọi Google API tùy tiện từ view/controller khắp nơi.

## 3. Data model tối thiểu nhưng không khóa nâng cấp

Bảng nghiệp vụ **được phép tạo từ đầu**; chỉ làm CRUD khi có yêu cầu. “Tối thiểu” nghĩa là chưa tạo dữ liệu giả/CRUD cho embedding, không phải gộp tất cả thành một bảng.

| Model | Trường quan trọng | Cơ sở quyết định lâu dài |
| --- | --- | --- |
| `User` | id/email/login | Đăng nhập một người, FK/owner_id có thể dùng khi mở multiuser |
| `Item` | `id UUID`, owner_id, kind, title, description, note, saved_at, published_at nullable, favorite, deleted_at, user_edit_version, classification_status | Tri thức độc lập vị trí lưu; saved_at = thời điểm tiếp nhận **đầu tiên** của Item |
| `Source` | id, item_id, original_url, canonical_url, platform, platform_id nullable, captured_at, published_at nullable, source_metadata | Nguồn gốc có thể gắn nhiều URL vào Item; ngày đăng nguồn khác ngày gửi |
| `CaptureEvent` (P0) | id UUID, item_id, owner_id, source_channel, raw_kind, raw_text/original_url, server_received_at, client_sent_at nullable, idempotency_key, status | **Một lần gửi thực sự là một Event**; giờ server/raw input bất biến; gửi lại URL tạo Event mới, retry cùng key trả Event cũ |
| `Asset` | `id UUID`, item_id, role, mime, size, sha256, original_filename, content_version | File gốc/thumbnail/derivative được phân biệt |
| `StorageLocation` | id, asset_id, `provider='google_drive'`, provider_file_id, status, verified_at, provider_revision | Chỉ có 1 location lúc đầu; thêm location không sửa Item |
| `Topic` | id, parent_id nullable, name, archived | Lĩnh vực root/chủ đề con |
| `Project` | id, name, description, archived | Khác chủ đề, là công việc/dự án |
| `Tag` | id, name | Nhãn tự do |
| `ItemTopic / ItemProject / ItemTag` | item_id, reference_id, origin, user_pinned, confidence nullable, method_version nullable, source_version nullable | Tự gán nhóm **thực sự**, có nguồn/cơ sở; AI không ghi đè nhóm thủ công |
| `RelatedItem` | item_a_id, item_b_id, relation_type, confidence nullable, method_version, source_version, reason, status | Cặp hai Item khác nhau, thứ tự canonical và unique; **liên quan không tự đồng nhất/gộp dữ liệu** |
| `DerivedContent` | id, asset_id/item_id, type, text/ref, source_locator, processor, processor_version, input_hash, status, created_at | Text PDF/web/subtitles hiện tại; OCR/ASR phiên bản sau |
| `Job` | id, kind, item_id nullable, idempotency_key, state, attempt, lease_until, retry_at, error_code, input_ref | Không mất tác vụ; mở rộng worker sau |
| `DriveAccount` | user_id, google_sub, root_folder_id, oauth_state, connected_at | **Token lưu riêng và được bảo vệ**, không nằm trong record xuất công khai |
| `ExportRecord` (mức gọn) | id, file_ref, schema_version, sha256, created_at | Theo dõi bản portable export/restore |
| `KnowledgeExport` (**chỉ tạo khi pilot ChatGPT được triển khai**) | item_id, exported_drive_file_id, source_version, exported_version, content_hash, status, last_synced_at, error_code | Một file văn bản đại diện cho một item, update cùng file; phát hiện stale và retry idempotent |

**Chưa tạo:** EmbeddingModel, ChunkEmbedding, Claim/Evidence, KnowledgeGraph, nhiều quyền người dùng, chat history, AI execution logs lớn. Khi thêm chúng chỉ FK vào Item/Asset/DerivedContent hiện có.

### 3.1. Quy tắc bất biến

- `item_id` và `asset_id` là UUID; **không dùng Drive ID, URL, tên file làm primary key**.
- `drive_file_id` là thuộc tính của `StorageLocation`, không hiện diện khắp code nghiệp vụ.
- Ngày hệ thống UTC/timezone-aware, hiển thị Asia/Bangkok (UTC+7); `published_at` thiếu thì NULL, không suy đoán. **`CaptureEvent.server_received_at` bất biến; `Item.saved_at` lấy từ Event đầu tiên, không sửa bởi gửi lại, AI/worker/restore**.
- Dữ liệu người dùng sửa là **curated**, không đồng nhất với AI suggestion; lần xử lý lại không thay ngầm. **Ghi chú thuần chữ là Item riêng, giữ nguyên văn; nội dung gần giống thì tạo RelatedItem, không auto-merge**.
- Dữ liệu trích xuất giữ `input_hash` + `processor_version`. Khi file trên Drive đổi nội dung thì đánh dấu stale hoặc tạo bản mới, không khẳng định văn bản cũ còn đúng.
- Nguồn bị xóa/mất quyền vẫn giữ metadata và trạng thái `missing/inaccessible`, không xóa Item không hỏi.

### 3.2. Drive metadata giúp phục hồi khi database mất

- Khi upload blob, có thể lưu `item_id`/`asset_id` vào `appProperties`; vì trường này gắn với OAuth client, **không coi là bản sao duy nhất**.
- Với ID không nhạy cảm, cân nhắc thêm `properties` công khai tối thiểu để có thể phục hồi khi thay OAuth client, nhưng kiểm thử với Google API và không lưu ghi chú cá nhân trong properties.
- Bắt buộc lưu portable manifest có `schema_version` gồm item, file, Drive ID, checksum, nguồn, nhóm, ghi chú, trạng thái; có thể tái nhập database từ manifest.
- Trường `contentHints.indexableText` của Drive có thể cải thiện tìm file không có văn bản khi cung cấp nội dung đại diện ngắn; **không thay cho database full-text hoặc cam kết ChatGPT index ngay**.

## 4. Google Drive adapter và đồng bộ hai chiều tối thiểu

### 4.1. Interface không overengineer

`StoragePort.save(asset, stream) -> StorageLocation`  
`StoragePort.open(asset, user) -> viewer_url / stream`  
`StoragePort.stat(asset) -> status/size/modifiedTime/checksum`  
`StoragePort.delete_or_trash(asset)`  
`StoragePort.verify(asset) -> verification_result`

Bản đầu chỉ viết **DriveStorage**, còn FakeStorage in-memory phục vụ unit test. Không viết factory/worker đa cloud hoặc migration tool sớm.

### 4.2. Drive OAuth và upload

- Scope `drive.file` đủ cho file do app tạo/file được user mở có chủ đích; muốn import file Drive có sẵn ngoài phạm vi này phải có Picker/thủ tục cấp quyền. **Nếu đổi OAuth Client/Google Cloud Project phải test lại quyền**: cùng Client/cùng Project/Project mới có thể hành xử khác nhau, không mặc định luôn 404.
- OAuth External + Testing thường làm refresh token hết hạn sau 7 ngày; lúc triển khai thật cần kiểm tra publishing state và nút kết nối lại khi `invalid_grant`, không hứa refresh token tồn tại mãi.
- Với file >5MB và kết nối không ổn định, dùng **resumable upload**. Google Drive có thể cấp pre-generated file ID cho upload blob để retry sau timeout không nhân file; **không áp dụng cách đó tùy tiện cho Google Docs/Sheets native**.
- Sau mỗi upload, xác nhận file tồn tại, trả Drive file ID và checksum nếu có. Ghi thành công vào DB sau xác minh, không gộp trạng thái `link_saved` với `file_uploaded`.
- Chống hạn mức/429 với backoff; nếu quota tài khoản hết, job chờ hoặc báo, file tạm được giữ có thời hạn để retry.
- Không xây media proxy/phát video nâng cao trước; ưu tiên mở bằng Drive viewer đã đăng nhập, có fallback tải xuống khi preview không đạt. **Trạng thái đã upload thành công không đồng nghĩa video đã sẵn sàng phát trên Drive**. Nếu cần xem ngay, thử cache cục bộ có giới hạn dung lượng/thời hạn, không giữ mọi video mặc định.

### 4.3. Người dùng sửa file ngay trên Drive thì sao?

**Thiết kế từ đầu, triển khai tối thiểu:**
1. Lưu `provider_file_id, modifiedTime, size, checksum/revision`.
2. Khi mở một item: nếu cache quá hạn thì kiểm tra `files.get`; Drive trả 404 phải phân biệt không còn file và không còn quyền.
3. Tác vụ reconcile định kỳ rà các file thuộc folder ứng dụng; đánh dấu rename/move/delete/changed.
4. Khi nhu cầu tăng: chuyển sang **Drive Changes API** và lưu `startPageToken/newStartPageToken`; chưa cần webhook `changes.watch` trong bản đầu.
5. Với thay đổi nội dung: đánh dấu DerivedContent stale, chọn trích xuất lại theo yêu cầu hoặc nền; không ghi đè ghi chú/thông tin người dùng.
6. Với Google Docs/Sheets/Slides native, thiết kế `mime_type` và xử lý qua export/Docs API riêng; không nghĩ blob PDF và Google-native file là cùng một dạng.

## 5. Tách các pipeline xử lý để nâng cấp OCR/ASR/AI

```text
Capture(URL/text) -> transaction: CaptureEvent + Item/Source + Job -> ACK immediately
     -> Link: metadata -> optional Download/Upload/Verify Asset on Drive
     -> Text-only: preserve note verbatim; no Drive asset needed
     -> Extract available PDF/web/subtitles -> DerivedContent [text, locator, version]
     -> Search candidate groups/items -> auto-assign when confident OR suggest/unclassified
     -> RelatedItem with provenance -> Search index (rebuildable)
```

- Mỗi bước idempotent theo `item_id/asset_id + processor_version + input_hash`.
- Trích xuất nặng sau này chỉ là processor mới; không sửa bảng Item hoặc xóa văn bản cũ.
- Video transcript có `timestamp`, PDF có `page`, Excel có `sheet/cell` khi công cụ hỗ trợ; không bịa locator.
- Khi có embedding, tạo **bảng riêng** có `model_id/version/dimension`, không nhét vector vào Item/DerivedContent; có thể lưu nhiều thế hệ vector và switch model sau khi nghiệm thu.
- **OrganizationService tự gán nhóm đang có** nếu đủ tin cậy (không chỉ gợi ý), hoặc đề xuất/đưa vào Chưa phân loại; AI không được sửa nhãn do người dùng chốt. Project cần bằng chứng cụ thể, không suy từ từ khóa chung. Có thể tắt AI ngoài và giới hạn phí. Chi tiết: [CAPTURE_AND_ORGANIZE.md](CAPTURE_AND_ORGANIZE.md).

## 6. Worker và khả năng tăng tải

### 6.1. Phiên bản đầu

- Chạy **một worker** (cùng codebase Django) nhận job qua PostgreSQL `jobs`.
- Trạng thái `queued/running/retry/failed/done`; lưu `lease_until`, `attempt`, `next_retry_at`, `idempotency_key`.
- Giao dịch DB chỉ dùng để claim/complete, **không giữ transaction SQL khi tải/upload media kéo dài**.
- Dùng khóa/lease PostgreSQL có test crash và worker restart; có timeout/download quotas/concurrency giới hạn.
- Sau upload timeout mơ hồ, **phải kiểm tra Drive file bằng pre-generated ID hoặc appProperties** trước khi tạo bản sao khác.

### 6.2. Khi mở rộng

- Nhiều worker cùng process queue qua PostgreSQL lock; job interface không đổi.
- Nếu số job/worker lớn hoặc cần workflow schedule, thử Procrastinate/Chancy rồi migrate worker adapter (không làm trước).
- ASR/OCR có thể chạy worker riêng với CPU/GPU thích hợp, backend API và metadata không đổi.
- Docker Compose vẫn có thể chạy ở một máy; tách worker sang máy khác mới khi đo CPU/RAM thật.

## 7. SearchService và đường lên AI nghiên cứu

- API v1 dùng `SearchService.search(filters, query, cursor)` và `ReadKnowledgeService.fetch(item_id, parts)`. `OrganizationService` dùng ứng viên từ SearchService để tự gán nhóm, tìm và ghi `RelatedItem` có provenance; dữ liệu metadata riêng không đủ kết luận đã hiểu toàn video.
- Version 1 có **hai nhóm GIN index riêng** cho metadata `Item` (title/description/note) và text `DerivedContent` hiện hành. `SearchService` hợp nhất kết quả theo `item_id`, chấm điểm/ranking, lọc Project/Topic/Tag theo bảng quan hệ và giữ provenance/locator. Không tạo expression index JOIN xuyên bảng.
- Migration cần tạo **cấu hình text search `kt_vi` dựa trên `simple`, dùng từ điển lọc `unaccent`** cho các token tiếng Việt. Dùng cùng config cho `SearchVector` và `SearchQuery`, chỉ mục GIN phải khớp với biểu thức/cấu hình. **Không bọc tùy tiện hàm STABLE bằng `IMMUTABLE`**; không nhầm `SearchVectorField` với generated column tự cập nhật. Dùng pg_trgm hoặc phép tìm chuỗi cho số hiệu văn bản/tên viết tắt; đo `EXPLAIN ANALYZE`, bộ truy vấn có dấu/không dấu kể cả `đ/Đ`.
- Khi tăng dữ liệu lớn, có thể thêm Typesense/Meilisearch như backend tìm kiếm nhưng **không làm nguồn gốc dữ liệu**.
- ChatGPT Drive app có thể tìm và làm việc với file Drive nếu workspace hỗ trợ; **không thấy note/DerivedContent/projects chỉ nằm trong PostgreSQL và không hiểu MP4 thiếu transcript**. Thử một tài liệu văn bản đại diện/Item trên Drive rồi mới quyết định có dùng `KnowledgeExportService` hay không. Không cam kết định dạng Markdown/TXT/Google Docs đều được lập chỉ mục. Nếu cần truy vấn tag/project chính xác hoặc pilot không đạt, xây MCP sử dụng chính `SearchService`/`ReadKnowledgeService`.
- Câu trả lời trích nguồn dựa trên `item_id, drive_file_id, page/sheet/timestamp` có thật; file thiếu text phải báo rõ.

### 7.1. Ứng dụng tìm theo từ và theo nghĩa như thế nào?

Cập nhật ngày 21/12/2026, gồm [phần tìm theo từng đoạn](../evals/deep-start/TIM_THEO_TUNG_PHAN.md). [Kết quả đối chiếu với QLVB trên 1.000 câu](../evals/deep-start/DOI_CHIEU_QLVB.md).

**Khi gõ từ khóa**, [tìm mặc định](../apps/backend/search/queries.py) tra văn bản bằng PostgreSQL, gồm tiêu đề, mô tả, ghi chú và nội dung trích xuất đang có hiệu lực. Cách này hữu ích khi nhớ tên, cụm từ hoặc mã. Luồng mặc định không cần nạp mô hình tìm theo nghĩa.

**Khi bấm [Tìm nguồn khác](../apps/web/src/SearchScreen.tsx)**, ứng dụng giữ nguyên câu hỏi, giới hạn theo người dùng và bộ lọc, rồi lấy tối đa năm gợi ý. Nhánh tìm sâu chạy trên máy nếu có đủ mô hình. [Trường hợp thiếu mô hình](../apps/backend/search/related_sources.py) có cách tìm dự phòng. Kho Tri Thức không gửi câu hỏi sang QLVB.

| Bước | Ứng dụng đang làm gì? | Lợi ích và giới hạn |
| --- | --- | --- |
| Chia đoạn (chunking) | [Nhánh có ngữ cảnh](../apps/backend/search/deep_qlvb.py) tách nội dung thành đoạn tối đa 1.000 ký tự, hai đoạn kế nhau có 200 ký tự chung. Mỗi đoạn được gắn thêm tối đa 400 ký tự mô tả hoặc tiêu đề. Một bản rút gọn riêng ghép tiêu đề, 400 ký tự đầu của mô tả và 300 ký tự đầu của phần ghi chú đã làm sạch. | Đoạn giữa bài vẫn mang thông tin về chủ đề. Phần lặp giúp giữ câu đi qua ranh giới, đồng thời làm tăng lượng chữ phải xử lý. Ranh giới này có thể cắt qua một đoạn văn. |
| Tìm theo nghĩa (embedding) | [BGE-M3](../apps/backend/search/deep_encoder.py) chuyển văn bản thành dãy 1.024 số, gọi là véc-tơ. Ngoài cách chia trên, một nhánh khác đọc mô tả và ghi chú theo từng phần tối đa 192 từ, lặp lại tối đa 32 từ, thêm đầu đề và rút ngắn để vừa 256 đơn vị của mô hình (token). | Giúp tìm khi câu hỏi và ghi chú dùng từ khác nhau. Hai cách chia cùng tồn tại nên phải tính và lưu nhiều véc-tơ hơn. |
| Lưu và tra véc-tơ | [Bộ mã hóa](../apps/backend/search/deep_encoder.py) dùng lại kết quả theo nội dung và phiên bản mô hình. Khi tìm, ứng dụng so sánh véc-tơ câu hỏi với các véc-tơ trong phạm vi được phép đọc bằng NumPy. Có thể [tạo trước chỉ mục](../apps/backend/search/management/commands/prepare_deep_index.py). | Không cần cài pgvector. Sửa nội dung làm thay đổi khóa lưu. Dù đã tính sẵn véc-tơ, lượng so sánh mỗi lượt vẫn tăng theo số đoạn. Chỉ mục thư viện và bộ nhớ đệm véc-tơ có chức năng khác nhau. |
| Chọn và xếp lại | [BM25](../apps/backend/search/deep_lexical.py) tìm từ trong câu hoặc cặp câu. [Bộ xếp hạng](../apps/backend/search/deep_ranking.py) kết hợp các danh sách từ khóa và ngữ nghĩa. Khi kết quả đầu khớp mạnh, ứng dụng giữ ba mục đầu và chọn hai mục sau bằng độ khớp từng phần của câu hỏi (MaxSim). Những trường hợp còn lại vẫn dùng BGE chấm từng cặp câu hỏi và ghi chú. | Có thêm cơ hội đưa nguồn đúng lên đầu, tốn thêm thời gian. [Bộ chấm cặp](../apps/backend/search/reranking.py) giới hạn đầu vào 512 token. Đoạn quan trọng cuối một bài dài có thể nằm ngoài phần được chấm lại. |

**Khi có ít bằng chứng.** Ở lượt tìm sâu bằng câu hỏi gốc, API có thể trả thêm `evidence_status` với giá trị `insufficient`. Điều kiện này xét điểm kiểm tra ban đầu và điểm của từng nguồn còn hiển thị sau khi kiểm tra lại quyền đọc. Giao diện nhắc người dùng mở nguồn hoặc thêm chi tiết. Danh sách vẫn giữ nguyên. Lượt tìm mặc định, lượt có chi tiết bổ sung và cách tìm dự phòng đều bỏ qua trường này. Xem [quy tắc, kết quả đo và giới hạn](../evals/deep-start/TOC_DO_VA_CANH_BAO.md).

**Khi thông tin nằm trong tệp.** [Bộ tách đoạn](../apps/backend/search/deep_parts.py) giữ ranh giới trang PDF, khối DOCX, hàng trong bảng tính, dòng phụ đề và mốc có sẵn trong bản chép lời. Nó nhận diện đề mục Markdown và một số dạng đánh số. Phần dài được chia ở chỗ xuống dòng, hết câu hoặc khoảng trắng, tối đa 900 ký tự trước khi mã hóa. Tệp chưa trích được chữ chưa có dữ liệu cho bước này. Mốc thời gian thiếu hoặc sai không được suy đoán từ chữ.

[Bước tìm sâu](../apps/backend/search/deep_sources.py) so từng phần với câu hỏi. Nếu phần khớp nhất có điểm ngữ nghĩa ít nhất bằng điểm của cả ghi chú, hệ thống dùng phần đó khi xếp lại, giữ tối đa một kết quả cho mỗi ghi chú. Trước khi trả kết quả, hệ thống đọc lại quyền, bộ lọc, trạng thái xóa và đối chiếu phần được chọn với nội dung đang có hiệu lực. Dữ liệu đi kèm có thể gồm phiên bản tệp, mã phần trích, dấu kiểm tra đầu vào và vị trí. Thứ hạng không biểu thị xác suất câu trả lời đúng.

**Sau khi lưu.** [Tác vụ nền](../apps/backend/search/index_jobs.py) được xếp hàng sau khi giao dịch thành công. Nhiều lần sửa chung một mục dùng một việc chờ. Khi mục đổi trong lúc xử lý, tiến trình sẽ đọc lại bản mới ở lượt kế tiếp. Mô hình chạy cục bộ và được giải phóng sau khoảng 30 giây nhàn rỗi. Tệp đệm của các phần được nhóm theo lô tối đa 24 đoạn, khóa theo nội dung và phiên bản bộ mã hóa. Tọa độ lấy lại từ dữ liệu hiện tại. Khi thiếu tệp đệm, lần tìm sâu có thể phải tính bù.

### 7.2. Phương án mở rộng

[Phép đo trên 10.000 văn bản](../evals/deep-scale/README.md) cho thấy mức HNSW giữ nguyên số nguồn đúng trong năm kết quả đầu chưa nhanh hơn NumPy. Giữ pgvector trong bộ đo riêng, không đổi cấu trúc cơ sở dữ liệu ứng dụng. Cần đo tiếp trên thư viện có nhiều đoạn mỗi mục, có lọc quyền, thay tệp và thao tác đồng thời trước khi cân nhắc chuyển sang chỉ mục gần đúng.

## 8. API và frontend: không phải làm lại khi có Android native/MCP

**Versioned REST** `/api/v1/`. Nhóm tối thiểu: 
- **`POST /captures`** nhận URL/text, idempotency key, ACK gồm `capture_id/item_id/server_received_at` sau commit; `GET /captures` và `GET /items/{id}/captures` cho lịch sử. `POST /ingest/links`/`POST /items/notes` chỉ là adapter mỏng nếu giữ API cũ, không có hai quy trình nhận cạnh tranh; `POST /uploads` cho file,
- `GET /session` trả trạng thái đăng nhập và CSRF token, `POST /session` đăng nhập và trả token mới, `DELETE /session` đăng xuất. Hai lệnh ghi dùng cookie session cùng `X-CSRFToken`. Phạm vi thư viện và lịch sử luôn theo tài khoản đăng nhập.
- `GET /items`, `GET /items/{id}`, `PATCH /items/{id}`,
- `GET /search`, `GET /items/{id}/content`,
- `GET /groups`, `POST /groups`, `GET /items/{id}/related`, `GET /items/{id}/organization` (auto-assigned/suggested/unclassified, nguồn quyết định),
- `GET /jobs/{id}`, `GET /assets/{id}/open`,
- `GET /integrations/drive/status`, `POST /integrations/drive/connect` trả URL OAuth áp dụng PKCE, `GET /integrations/drive/callback` xử lý một lần theo session.

- Không gọi Drive API trực tiếp từ React với token toàn quyền; React chỉ dùng backend API.
- React + Mantine: Thêm, Thư viện, Chi tiết, Tìm kiếm (có thể cùng Thư viện), Cài đặt. **Thumbnail phải qua endpoint/cache nội bộ**, không dùng URL `thumbnailLink` ngắn hạn của Drive trực tiếp cho 30–50 cards.
- Mỗi card/chi tiết hiển thị **trạng thái nhận link / lưu file / trích văn bản / tự phân nhóm** riêng, không chỉ một nút “Hoàn tất”. Có **Lịch sử tiếp nhận theo Event** (mỗi lượt gửi một dòng) và **Thư viện theo Item** (một card/nội dung), lọc theo ngày gửi. Chi tiết Item có nhóm đã gán, đề xuất và mục liên quan.
- Android PWA Share Target thử trên thiết bị thật; fallback dán link là bắt buộc. Nếu về sau cần native push/share thì dùng API sẵn.
- Không làm UI admin đa role, streaming player riêng, thiết kế bảng nhiều trăm cột.

## 9. Triển khai, bảo mật và sao lưu theo mức vừa đủ

- Docker Compose trên 1 máy: `web (Django)`, `worker (same image)`, `postgres` và `caddy/HTTPS` khi có domain, frontend bundle tĩnh. Thêm volume nhỏ cho **cache thumbnail bền vững qua deploy**; đây là cache có thể tạo lại, không phải kho file gốc. Cache video là tùy chọn có quota/TTL sau phép thử.
- Dùng Django Auth một tài khoản, mật khẩu/session/HTTPS, token Drive phía backend; không cần Auth0/Keycloak/RBAC.
- Chuẩn bị `owner_id` ngay trong model để sau có thể cho nhiều người kết nối Drive khác nhau mà không gắn nhầm file.
- Tiền xử lý URL để chống SSRF và không cho worker tự do tải địa chỉ nội bộ; giới hạn tệp, tổng dung lượng temp và timeout.
- `pg_dump` + versioned JSON manifest định kỳ lên Drive, bản tải về Windows hoặc kho khác (độc lập Drive) theo lịch; thử phục hồi từ file dump và manifest.
- Không đưa OAuth token, dữ liệu media cá nhân, backup hoặc file .env lên GitHub; không dùng GitHub Actions làm nơi lưu file video.
- CI tối thiểu: Django migrations/tests + frontend build/typecheck + integration tests với fake Drive; kiểm thử thật trên Drive test folder trước khi bật production.
- Không bật Prometheus/Grafana/Sentry enterprise lúc đầu; log lỗi job, upload, Drive OAuth, backup và cảnh báo khi không thể lưu.

## 10. Kịch bản nâng cấp và chi phí thay đổi

| Kịch bản | Giữ nguyên | Phần bổ sung | Mức độ nếu theo v4.6 |
| --- | --- | --- | --- |
| Drive 500GB hết hạn, cần B2/R2 | Item/Asset/Groups/Search/API | StorageAdapter + move/verify | **Trung bình**, tránh sửa dữ liệu nghiệp vụ |
| Drive file bị xóa/đổi tên thủ công | Item/group/notes | Reconcile, Drive changes feed | **Thấp–trung bình** |
| Thêm OCR/ASR | Originals, asset refs, API | Processor, DerivedContent + search indexing | **Thấp–trung bình** |
| Thêm vector search/RAG | File, text, item ID | pgvector, chunk/model tables, search backend | **Trung bình**, không phải di chuyển DB |
| Tăng số worker | Job schema + ingest flow | Worker concurrency/queue library | **Thấp–trung bình** |
| Thêm ChatGPT MCP | Search/Read services | MCP endpoints + auth/tunnel | **Trung bình**, không làm lại API |
| Thêm Android native | API/services | Capacitor/Flutter/React Native shell | **Trung bình**, không viết lại backend |
| Thêm 2–5 người dùng | owner FK và API | Quyền, per-user Drive connect, UI user mgmt | **Trung bình**, phải thử access boundaries |
| Tăng tới rất nhiều dữ liệu | Postgres | Index/partition/search engine, scaling workers | **Trung bình–cao**, có thể đo rồi làm |
| Đổi Python/Django | Domain services/models | Dependency bumps, migrations và test | **Thấp–trung bình** khi pin LTS |

Các mức là **ước lượng kiến trúc**, không có bảo đảm phần mềm sẽ nâng cấp bằng một nút. Phải viết test với tài liệu và file thật để xác minh.

## 11. Các lỗi v4.3 phải tránh

1. Không nhét trực tiếp `drive_file_id` vào mọi bảng và coi nó là item ID.
2. Không dùng SQLite FTS5 riêng rồi cho rằng chuyển PostgreSQL FTS là tự động.
3. Không ghi đè output AI lên ghi chú và nhóm đã do người dùng chỉnh.
4. Không lưu duy nhất danh mục trong DB mà không có portable manifest.
5. Không đặt DB live trong thư mục Drive sync.
6. Không cho file Drive bị sửa mà bản trích xuất tiếp tục được coi là mới nhất.
7. Không xem link đã lưu = video đã tải = file đã sao lưu.
8. Không để job retry tạo file Google Drive trùng do phản hồi timeout.
9. Không hứa Google Drive ChatGPT app tự hiểu phụ đề/video hoặc metadata riêng của ứng dụng.
10. Không mặc định scope `drive.file` xem được mọi file cũ trong Drive.
11. Không code sẵn API/microservices/provider/storage/CDN không dùng.
12. Không yêu cầu bảo mật enterprise nhưng cũng không mở Google OAuth token trên frontend/public endpoint.

## 12. Nguồn kiểm chứng chính thức và điểm phải thử

- Django LTS hỗ trợ tới April 2028 và khuyến nghị PostgreSQL production: https://www.djangoproject.com/download/ · https://docs.djangoproject.com/en/6.0/faq/install/
- Django 5.2 migration và PostgreSQL: https://docs.djangoproject.com/en/5.2/topics/migrations/ · https://docs.djangoproject.com/en/5.2/ref/databases/
- Drive scope `drive.file`: https://developers.google.com/workspace/drive/api/guides/api-specific-auth
- Drive file properties/appProperties: https://developers.google.com/workspace/drive/api/guides/properties
- Drive resumable upload / pre-generated IDs: https://developers.google.com/workspace/drive/api/guides/manage-uploads
- Drive Changes API: https://developers.google.com/workspace/drive/api/guides/manage-changes
- Drive native export và giới hạn: https://developers.google.com/workspace/drive/api/guides/manage-downloads
- Drive error/quota: https://developers.google.com/workspace/drive/api/guides/handle-errors · https://developers.google.com/workspace/drive/api/guides/limits
- OAuth testing 7 days: https://developers.google.com/identity/protocols/oauth2
- PostgreSQL vector sau: https://github.com/pgvector/pgvector
- ChatGPT Drive app: https://help.openai.com/en/articles/10929079-google-drive-app-and-setup-in-chatgpt
- Django Ninja/Mantine/Vite: https://django-ninja.dev/ · https://mantine.dev/ · https://vite.dev/

**Cần thử thật**: Drive OAuth/connections, metadata recovery, upload timeout, sync edits, Django/Postgres restore, tiếng Việt không dấu, video/cloud IP, React PWA trên Samsung/Windows, ChatGPT Drive app theo workspace. Chưa có test nào đã được thực hiện trong repo này.


## 13. Điều chỉnh sau phản biện kỹ thuật (R2) — không mở rộng hệ thống vô ích

### 13.1. Đồng bộ văn bản tri thức cho ChatGPT: pilot trước, sản xuất sau

**Khoảng trống thật:** Google Drive app không tự thấy `Item.note`, `DerivedContent.text`, Project/Topic/Tag trong PostgreSQL. Một MP4 trên Drive cũng không có nghĩa ChatGPT đã nghe/xem được nó.

**Đề xuất tối thiểu:** `KnowledgeExportService` xuất **một file đại diện cho mỗi Item** lên thư mục `Kho Tri Thuc/ChatGPT_Index` theo phiên bản. Chỉ nội dung có thật: ID/tiêu đề, nguồn + link file, lĩnh vực/chủ đề/dự án, ghi chú, văn bản web, phụ đề/transcript khi có, thời điểm cập nhật. Giới hạn kích thước; văn bản rất dài được chia/trích rõ ràng, không khẳng định đã xuất đủ khi bị cắt. **Đừng tự tạo thêm một bản tổng hợp cho mọi dự án nếu chưa có yêu cầu**.

- **Pilot 5–10 Items**: tạo lần lượt Markdown, TXT và Google Docs; kiểm tra trên chính Google Drive app của ChatGPT được phép dùng. Ưu tiên định dạng có kết quả thực tế tốt nhất, không mặc định mọi file được lập chỉ mục/đọc.
- Khi bật: mỗi Item có `source_version/content_hash`, `exported_version`, `exported_drive_file_id`, `sync_status`, `last_synced_at`. Tạo file một lần; các lần thay đổi *update cùng file*, dùng job idempotent, debounce sửa liên tiếp; chỉ báo synced sau Drive xác nhận.
- Khi bản xuất cũ hơn PostgreSQL, hiện trạng thái **chưa đồng bộ** trong Settings/job; không ngầm xem Drive là nguồn chân lý. Nếu xóa mềm, xử lý trạng thái bản xuất theo quy tắc nhất quán để ChatGPT không tiếp tục đọc nhầm bản đang bị xóa.
- Không gửi thông tin nhạy cảm/secret lên index; dữ liệu người dùng đã cho phép xuất. Video không có phụ đề phải ghi **chưa có transcript**, không tự diễn giải nội dung.
- Nếu plugin Drive không hỗ trợ nội dung/metadata cần thiết: **bỏ qua xuất hàng loạt và chuyển sang MCP read-only** khi người dùng yêu cầu, dùng SearchService/ReadKnowledgeService đã có.

### 13.2. Drive OAuth khi đổi máy hoặc Client ID

- **Di chuyển host nhưng giữ Google Cloud Project và OAuth Client hiện hành**: cấu hình redirect URI/secret/refresh token theo quy trình, kiểm thử upload/đọc; không tạo project mới chỉ để đổi máy.
- Kiểm thử riêng **(a) giữ nguyên Client, (b) Client mới cùng Project, (c) Project mới**, đối chiếu trên file thực và truy vấn `files.get`; phân biệt `403`, `404`, `invalid_grant` và file đã bị xóa. Không khẳng định mọi đổi Client đều gây lỗi.
- Portable manifest + `appProperties/properties` không tự cấp quyền ứng dụng mới. Khi quyền không đủ, cân nhắc Google Picker/cho chọn lại file phù hợp. **Không tự nâng scope lên `drive.readonly`**: đây là scope restricted, chỉ cân nhắc sau đánh giá yêu cầu và quy trình xác minh.
- Ghi hướng dẫn phục hồi đơn giản cho một tài khoản; chỉ triển khai công cụ cấp quyền lại hàng loạt nếu có tình huống thật.

### 13.3. Thumbnail và video: tách trải nghiệm khỏi giới hạn Drive Viewer

- Drive API `thumbnailLink` **ngắn hạn và không thiết kế dùng trực tiếp trong web app vì CORS/auth**. Worker sinh ảnh WebP/JPEG từ ảnh/video/PDF khi có thể; thumbnail nội bộ được phục vụ bởi Django/web server và lưu ở **volume cache bền vững**, key theo asset_id + content hash.
- **KT-010 PDF:** dùng `pypdfium2` render **trang đầu** ra Pillow rồi lưu WebP/JPEG; `pypdf` không render. Kiểm thử PDF lỗi/khóa, giới hạn trang/chiều ảnh/RAM; xác minh wheel và notices của binary PDFium trên Windows/Linux trước khi đóng gói.
- **KT-010 ảnh điện thoại:** dùng `PIL.ImageOps.exif_transpose()` **trước khi resize/crop** để xử lý EXIF Orientation (xoay/lật gương), thử cả **8 orientation**. Chỉ xử lý bản thumbnail; giữ nguyên ảnh gốc trên Drive. Với HEIC chưa có decoder, sử dụng placeholder/lỗi rõ, không làm sai ảnh. Thumbnail xuất không giữ metadata EXIF riêng tư không cần thiết.
- Lười tải/lazy-load ảnh ở danh sách, placeholder khi chưa có thumbnail; có chính sách regenerate sau khi cache bị mất. Không phải lưu thêm thumbnail gốc trên B2/R2.
- Google Drive có thể đang xử lý video sau upload. Phân biệt `file_saved` và `preview_ready`/unknown; không hứa chắc độ trễ cụ thể. **Cache video cục bộ ngắn hạn** (có TTL và giới hạn tổng dung lượng/LRU) chỉ bật nếu thử playback và ổ đĩa thật cho thấy đáng giá. Cache không phải bản sao vĩnh viễn, phải bảo vệ endpoint và giới hạn Range/size.

### 13.4. Chọn parser PDF dựa trên benchmark và nghĩa vụ giấy phép

- **Tách thumbnail và đọc chữ:** `pypdfium2` được chọn cho thumbnail PDF ở `KT-010`; ở `KT-102` so sánh **ba thư viện `pypdf`, `pypdfium2`, `PyMuPDF` trên 20–30 PDF tiếng Việt thực** (quyết định/quy hoạch/pháp luật, bảng biểu, dấu Unicode, file scan).
- Đo **chất lượng trích chữ Unicode/dấu, thứ tự đọc, đúng trang/locator, thời gian cùng máy, RAM và khả năng render thumbnail**. Với `pypdfium2` cần dùng đúng API trích Unicode (ví dụ `get_text_bounded()` tùy trường hợp), không mặc định mọi API trả text đủ ký tự.
- Kiểm tra giấy phép: **`pypdfium2` Apache-2.0/BSD-3-Clause** cùng binary/dependencies cần notice phù hợp, **PyMuPDF AGPL hoặc thương mại**. Không chọn extractor chỉ vì `pip install` dễ hoặc tuyên bố nhanh hơn 20–30 lần. Chốt extractor trong KT-102 sau phép thử, không tự coi thumbnail renderer là thư viện đọc text tốt nhất.

### 13.5. Tìm kiếm tiếng Việt PostgreSQL: tránh sai migration/index

- Tạo extension `unaccent` và `pg_trgm`, cấu hình `kt_vi` sao chép `pg_catalog.simple`; thiết lập mapping với từ điển lọc `unaccent` trước `simple` cho các token cần thiết. Mẫu tham khảo (phải thử trên Postgres được pin phiên bản):

```sql
CREATE EXTENSION IF NOT EXISTS unaccent;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE TEXT SEARCH CONFIGURATION kt_vi (COPY = pg_catalog.simple);
ALTER TEXT SEARCH CONFIGURATION kt_vi
  ALTER MAPPING FOR hword, hword_part, word
  WITH unaccent, simple;
```

- Rà các token type `asciiword/asciihword/hword_asciipart` và các trường hợp số hiệu văn bản, rồi bổ sung mapping đúng; không chỉ dùng ba loại token trên và tuyên bố bao phủ tiếng Việt.
- `SearchVector(..., config='kt_vi')` và `SearchQuery(..., config='kt_vi')` phải đồng nhất; GIN expression index hoặc tsvector được duy trì phải khớp truy vấn; `SearchVectorField` tự nó không đồng nghĩa generated column.
- **Thiết kế đã chọn cho KT-104:** dùng **hai expression GIN index riêng** trên các cột thuộc cùng bảng: (1) `Item.title/description/note` và (2) `DerivedContent.text`. Không thể tạo expression index JOIN xuyên `Item` và `DerivedContent`; cũng không mặc định dồn vô hạn PDF/transcript vào một `Item.search_vector`.
- Expression GIN index được PostgreSQL cập nhật khi hàng nguồn thay đổi. `SearchService` dùng hai truy vấn index, lấy các `item_id` phù hợp (ví dụ `UNION`/subquery), xếp hạng gộp và **lọc chỉ phiên bản `DerivedContent` hiện hành**; giữ snippet/locator. Sửa Item không cần lập lại vector từ toàn PDF. Nếu văn bản cực dài vượt giới hạn `tsvector`, phải giới hạn/chia bản ghi theo trang/đoạn khi cần, không làm chunk/RAG sớm.
- Test sửa title/note, thêm phiên bản trích xuất mới, đổi active/stale, xóa mềm, lọc nhóm và hiển thị nguồn trúng; `EXPLAIN (ANALYZE, BUFFERS)` chứng minh index được dùng. Chỉ cân nhắc `SearchVectorField`/bảng search hợp nhất sau khi benchmark cho thấy hai chỉ mục không đủ; nếu dùng vector lưu vật lý phải có cơ chế cập nhật, vì field không tự đồng bộ.
- Không tạo wrapper `IMMUTABLE` thiếu chứng cứ cho `unaccent()` vốn có những phụ thuộc cấu hình. Sử dụng từ điển filter trong text search config khi phù hợp; nếu cần normalization khác, thiết kế index và rebuild với kiểm thử.
- Test có dấu/không dấu, `đ/Đ`, tên người, tên KCN, luật/số hiệu văn bản, typo/trigram; dùng `EXPLAIN (ANALYZE, BUFFERS)` để xác nhận index được dùng. Không ghi KPI mili-giây như kết quả đã đạt.

### 13.6. Ranh giới P0/P1 để tránh overengineering

**P0:** PostgreSQL đã chốt; Google Drive; ID nội bộ; frontend thư viện có thumbnail/cache; worker + video status; trích chữ nhẹ; search config/FTS test; auth đơn giản và backup.  
**P1 sớm:** thử ChatGPT Drive và bộ xuất văn bản theo phiên bản trên 5–10 item, thử OAuth recovery khác Project/Client.  
**P1 có điều kiện:** video cache tạm, per-item export số lượng lớn, MCP read-only nếu pilot Drive không đáp ứng.  
**Chưa làm:** OCR/ASR toàn kho, multi-cloud storage, vector DB, OAuth server MCP doanh nghiệp hoặc hệ thống realtime lớn.

**Nguồn chính thức:**  
- Drive file thumbnail/expiry/CORS: https://developers.google.com/workspace/drive/api/reference/rest/v3/files  
- Drive scopes: https://developers.google.com/workspace/drive/api/guides/api-specific-auth  
- Drive metadata/properties: https://developers.google.com/workspace/drive/api/guides/properties  
- Drive resumable upload/pre-generated IDs: https://developers.google.com/workspace/drive/api/guides/manage-uploads  
- Google Drive app ChatGPT: https://help.openai.com/en/articles/10929079-google-drive-app-and-setup-in-chatgpt  
- PostgreSQL unaccent/dictionaries: https://www.postgresql.org/docs/current/unaccent.html  
- Django full-text search: https://docs.djangoproject.com/en/5.2/ref/contrib/postgres/search/  
- PyMuPDF licensing: https://pymupdf.io/licensing

### 13.7. Quyết định chốt bổ sung cho Codex (v4.6)

| Task | Quyết định thực thi | Điều kiện nghiệm thu |
| --- | --- | --- |
| **KT-010** | `pypdfium2` render thumbnail trang đầu PDF; Pillow `ImageOps.exif_transpose` trước resize ảnh điện thoại | PDF lỗi/khóa không làm sập worker; đủ 8 hướng EXIF, ảnh gốc không đổi; cache WebP/JPEG bền vững, tạo lại được |
| **KT-102** | Benchmark **pypdf / pypdfium2 / PyMuPDF** để chọn extractor chữ tiếng Việt (độc lập renderer thumbnail) | 20–30 PDF thật, đo chữ/dấu/trang/tốc độ/RAM, kiểm giấy phép và fallback; không bịa kết quả |
| **KT-104** | Hai nhóm GIN index `Item` và `DerivedContent`, tìm bằng `SearchService` hợp nhất item ID | Tìm có/không dấu, đ/Đ, số hiệu, bản text mới/stale và `EXPLAIN ANALYZE` đều đúng |

**V4.6 là baseline tài liệu để triển khai**, không phải ứng dụng đã PASS. Giữ Google Drive chính, PostgreSQL đã chốt, một backend/worker, không thêm dịch vụ chỉ vì 3 điều chỉnh này.

## 14. Quyết định v4.7 về kỹ thuật tiếp nhận và tự tổ chức

**Nguồn chuẩn nghiệp vụ và 17 ca N01–N17:** [CAPTURE_AND_ORGANIZE.md](CAPTURE_AND_ORGANIZE.md). Phần này bổ sung hệ quả schema/migration, không lập hợp đồng nghiệp vụ khác.

### 14.1. Migration và tính nhất quán

1. Tạo `CaptureEvent`: UUID PK, FK owner/item, kênh, raw input URL/text, giờ server UTC timezone-aware bất biến, giờ client tham khảo, idempotency key unique theo requester/kênh khi key có giá trị. Giao dịch **Event + tìm/tạo Item + Job**; ACK sau commit. Test các request song song.
2. `Item.saved_at` lấy từ Event đầu tiên; Event nhiều-một với Item. Trùng URL sau một ngày tạo Event **mới**, nhưng HTTP retry cùng request key trả về Event **cũ**. Chỉ gộp Item khi có danh tính nguồn được chứng minh (provider canonical ID/hash), không vì cùng chủ đề.
3. Ghi chú thuần chữ lưu nguyên văn ở `Item.note`; hai ghi chú cùng chủ đề vẫn là hai Item. Gửi URL kèm chú thích thì bảo lưu chú thích **từng CaptureEvent**; không overwrite ghi chú curated; tìm được nội dung chú thích qua SearchService dù hai GIN index trên Item/DerivedContent không trực tiếp bao phủ Event.note.
4. `RelatedItem` là cặp Item khác nhau chuẩn hóa thứ tự để chống trùng hai chiều, có reason/confidence/method/source version và status. Assignment lưu origin/user_pinned/confidence/method/source version; thay model/source không được xóa nhãn thủ công.
5. `CaptureEvent` index B-tree theo (owner, server_received_at DESC, id), unique partial (owner, channel, idempotency_key) khi key khác NULL. Giữ hai nhóm GIN FTS v4.6 trên Item và DerivedContent, không thêm chỉ mục search server riêng.
6. Backup/portable manifest và restore phải giữ CaptureEvent/RelatedItem/assignment, giờ server và raw input, không chỉ Item/Asset. Event lưu được dù worker, Drive hoặc AI lỗi.

### 14.2. Phân chia trách nhiệm

`CaptureService` giữ transaction/ACK; `IngestionService` lấy nội dung nguồn sau commit; `OrganizationService` tìm nhóm đã có và tự gán/RelatedItem; `SearchService` trả ứng viên từ Postgres, `ClassificationPort` đánh giá rule/AI khi có quyền. **Không dùng một trạng thái DONE** cho tất cả các bước: source_fetch, asset_storage, content_extract, organization độc lập.

**Không phát triển sớm:** Redis, semantic/pgvector, Meilisearch, OCR/ASR hàng loạt, phần mềm Android native hoặc MCP chỉ vì nghiệp vụ mới. Gate A là lưu ngay, Gate B mới yêu cầu tự nhóm có chứng cứ. Không cam kết chất lượng AI trước benchmark.

## 15. Handoff thiết kế sau G01–G17 / G00 lần hai — 20/11/2026

**Lưu ý về thẩm quyền:** đây là các **phương án kỹ thuật cho task được giao**, chưa chốt một editor mới, API AI, schema mới hay vendor mới; phải đọc [INDEX KT-114–121](workstreams/notes-ux-20261120/INDEX.md) trước khi sửa code. Nguồn thẩm định [PR #47](https://github.com/cavoixanh638/kho-tri-thuc/pull/47) vẫn đang mở và không được coi là đã merge.

### 15.1. Cái đã có và cái không được tạo lại

| Luồng | Schema/contract hiện tại | Bổ sung chỉ khi test xác nhận thiếu |
| --- | --- | --- |
| Editor | `Item.note` raw Markdown, `Item.user_edit_version`, API PATCH; UI `ItemScreen` dùng Textarea, `KnowledgeText` dùng react-markdown/remark-gfm | Editor `Edit / Edit+Preview / Read`, quản lý draft/concurrent edit; **không có split editor hiện tại**, không lưu HTML thay cho raw |
| Nguồn | `Source` → `Item`, `Asset` và `StorageLocation`; `DerivedContent.source_locator` JSON/processor_version; `ReadKnowledgeService` trả parts/locator | Adapter validate locator có version, viewer page/time. **Không áp invariant 1 Source = 1 Asset** nếu model cho nhiều asset/version |
| Android share | PWA manifest `share_target`, `sharedCapture`, `CaptureScreen`; `CaptureService` có idempotency | QA trên Android thật, trải nghiệm quick capture, lỗi mạng/retry. **Chưa có bằng chứng offline queue**, không báo ACK trước DB |
| Nhóm/related | `Topic.parent`, `ItemTopic` M:N, `OrganizationService`, `RelatedItem` có reason/source_version, `user_pinned` | UI backlinks và multi-view chỉ là các **projection** cùng Item, không tự tạo graph DB |
| AI review | Bản biên soạn và DerivedContent tách biệt, không tự overwrite | Nếu được duyệt: suggestion versioned, diff/accept/reject, không gọi model khi chưa có quyền/chi phí |

### 15.2. Thứ tự cổng và nguyên tắc thử

- **CORE (KT-114):** corpus 10.000 Item tổng hợp trong DB cô lập, SHA/restore/media nguồn theo phạm vi được phép; Windows acceptance đang có **không** thay cho Android/K12, 100GB thật **NOT_RUN** nếu chưa thử.
- **UX-P0 (KT-115/116/117):** chọn editor sau so sánh ba hướng (Textarea+preview mới, CodeMirror 6, họ ProseMirror/Tiptap/Milkdown) theo license/IME/GFM; locator phải có asset/source/version thật và player có streaming/Range, không gán timestamps giả; share target hiện có chỉ cần hoàn thiện/test thật.
- **UX-P1 (KT-118/119):** view/table/card/timeline cùng Item ID và filter; related/backlinks phân biệt explicit link, cùng nhóm, lexical suggestion; không phát biểu semantic hay “video đã hiểu” nếu chỉ có title/metadata.
- **UX-P1 conditional/UX-P2 (KT-120/121):** AI diff/suggestion và metadata template không được tự bật; cần lệnh và kiểm quyền, version, chi phí. Không đổi PostgreSQL/Drive hay dùng code của Obsidian/AFFiNE mà chưa kiểm giấy phép chính xác.
- Cột điểm sản phẩm trong nghiên cứu chỉ là đánh giá tài liệu, không dùng tính trung bình để chứng nhận hiệu năng. Các nguồn beta/preview phải có nhãn, không suy thành GA hoặc tương đương API toàn bộ.

### 15.3. Quy tắc tích hợp nhiều agent

Mỗi agent sửa đúng file thuộc task; API/type/stylesheet/runner và `CURRENT_STATE.md` là file chung cần G00 ghép sau. Nếu cần migrate model, phải có backfill, rollback và test DB mới/restored; không viết đè lịch sử Event hoặc user note. Báo cáo PR có Code SHA/Tested SHA và PASS/FAIL/NOT_RUN. Nghiệp vụ chuẩn ở CAPTURE_AND_ORGANIZE, tiến độ ở CURRENT_STATE, tiêu chí ở ROADMAP_AND_TESTS.

## 16. Bổ sung bắt buộc: Thư mục và bài tri thức có cấu trúc cha–con (20/11/2026)

**Phát hiện kiểm mã PR #57:** `Topic.parent` chỉ biểu diễn folder→folder; `ItemTopic` là quan hệ many-to-many folder→Item; `RelatedItem` là cặp tương quan không có hướng (`item_a < item_b`), **không phải** cha→con giữa bài. Cây `KnowledgeTree` đang chỉ render `Topic`, note được tải trong list bên phải; chế độ List/Table/Card/Timeline của KT-118 **không khắc phục khoảng trống này**. Chi tiết task [KT-122](workstreams/notes-ux-20261120/KT-122-FOLDER-EXPLORER.md) và [KT-123](workstreams/notes-ux-20261120/KT-123-NOTE-HIERARCHY.md).

### 16.1. Ba quan hệ lưu khác nghĩa

1. `Topic.parent`: **thư mục cha–thư mục con**, giữ giới hạn chu trình, owner, depth 64 và không trùng sibling name.
2. `ItemTopic`: **ghi chú thuộc thư mục**, M:N **không duplicate Item UUID/Asset**, thêm quyết định “vị trí chính” sau khi so sánh các thiết kế dữ liệu và migrations. Folder trong Postgres là virtual; Drive file ID không chuyển theo folder mỗi lần người dùng kéo thả.
3. **Directed Item hierarchy mới (design proposal):** `parent_item_id`→`child_item_id`, 1 cha cấu trúc trực tiếp/Item nếu chọn mô hình cây đơn giản, có `sort_order`, owner/cycle checks/transaction, version/audit; không tái sử dụng `RelatedItem(similar)` vì đảo chiều `item_a<item_b` là canonical pair, không biểu diễn quyền cha/con. Có thể thiết kế FK trong Item hoặc bảng ItemHierarchyEdge sau ADR, nhưng không được mặc định đã code.

Liên kết Markdown A→B/backlink là **reference**, quan hệ `RelatedItem` là **similarity/candidate**; chỉ liên kết có user confirmation mới là structural parent. Heading H1..H6 tổ chức **mục lục bên trong cùng một Item**, không tạo Item con ẩn.

### 16.2. Hợp đồng UX và các bất biến

- Explorer trái **chung một cây thư mục và ghi chú**, tạo và mở ghi chú trực tiếp trong folder, kéo thả/move folder và note với thao tác bàn phím tương đương, breadcrumb, note outline, panel cha/con và backlink riêng. Từ chiều rộng <=1100px ở PR #57 cây đang ẩn ban đầu sau nút “Mở mục lục kho tri thức”: phải đưa trạng thái mở cây dễ tìm, nhớ khi chuyển view.
- Một Item có thể ở nhiều thư mục; hiện “home” và shortcut bằng cùng UUID. Chuyển home không xóa các quan hệ nhánh phụ đã pinned, không thay `CaptureEvent`, `Asset`, `Source`, `StorageLocation` hoặc `Item.note`. Không thay label “Bộ sách/Chương” của `Topic` thành quan hệ Item parent giả.
- API phân trang/lazy: 10.000 Item không tải toàn bộ note cho sidebar; count distinct theo ancestor, không double count multi-branch. Mọi thay đổi chốt qua DB transaction/CSRF/owner; bảo vệ concurrent rename/move, cycle, archived, deleted, rollback migration + backup/restore/export.
- **Phạm vi triển khai:** KT-122 là folder mixed explorer, KT-123 là note→note; tách PR để có thể test độc lập. Base phát triển phải là **PR #57 `codex/notes-ux-integration` chưa merge**, tránh bỏ qua KT-118/119 và không double-apply #48–56. Đây là **spec**, code/test **NOT_RUN** cho hai task mới.

**Nguyên tắc quản lý tài liệu:** Một ghi chú Markdown là Item có UUID trong PostgreSQL (không nhất thiết là tệp .md vật lý trong folder Drive). Obsidian là chuẩn UX tham khảo; không sao chép plugin/code, không khẳng định Vault/Filesystem đã được thay bằng Drive virtual folder. Nếu cần xuất Obsidian-compatible folder sau này, làm bằng portable export rõ version, mapping UUID→path và liên kết, không lấy folder path làm khóa nghiệp vụ.

## 17. Bổ sung sau kiểm kê 38 nhóm năng lực của 17 sản phẩm (20/11/2026)

**Tách lớp thật:** `Topic.parent` cho folder→folder, `ItemTopic` cho folder→Item M:N, typed directed `ItemHierarchy` chỉ khi KT-123 được triển khai. `RelatedItem(similar)`/wiki-reference/backlinks **không phải structural parent**. File Explorer mixed trong KT-122 là **lớp UI trên cùng PostgreSQL**, không tạo folder vật lý Drive hay nhân `Item` một note/ba folder. Điều này là điều kiện để không lặp lỗi G00.

**Các lớp tính năng bị bỏ sót trong đợt PR57:**
- **KT-124 navigation:** Markdown source, wiki-link autocomplete resolved to stable UUID, backlink/unlinked mention, TOC H1–H6 và keyboard command palette. Cần định nghĩa parser/serialization và URL ownership, không viết đè Markdown khi đổi tên.
- **KT-125 smart collections:** saved owner-scoped query/filter với dynamic membership; tách khỏi `ItemTopic` folder vật lý/ảo; property chips từ dữ liệu hiện có, typed custom props phải ADR/migration nếu chứng minh cần. Tránh duplicating IDs và N+1.
- **KT-126 clipping:** URL/article/selection quotes và source locator/hash/version, “gửi vào Item đang có”; CaptureEvent mới/old retry phải đúng, extracted evidence khác với authored note. Không coi `SourceLinks` chỉ gắn URL là clip quote.
- **KT-127 portable vault:** Markdown per-note + manifest/UUID/multi-folder/Item parent/asset/Source/Event history; dry-run import/rollback, phân biệt với `KnowledgeExport` per-item và `pg_dump` DR backup. Không commit exported notes riêng tư lên GitHub.
- **KT-128 browser journeys:** Có code/test chưa chứng minh cùng thao tác end-to-end; test browser/Android có screenshot và SHA mới được nâng trạng thái UX_COMPLETE.
- **KT-129 evidence/triage:** ánh xạ AI suggestion/auto-group phải có giải thích/candidate/precision; không tự tạo nhóm theo title video thiếu transcript.
- **KT-130 conditional register:** OCR/voice/semantic AI/source-scoped notebook/Canvas/offline CRDT chỉ mở khi trigger rõ, không coi bị xóa vĩnh viễn.

**Đối chiếu mã thực:** `ItemScreen.tsx` có Textarea + Preview candidate PR57, không phải Obsidian inline editor đầy đủ; `LibraryViews` chỉ list/table/card/timeline, không phải saved queries; `SearchScreen` có q/filter URL, chưa có smart collection; `RelatedSources` có backlinks trích từ internal Markdown nhưng chưa user-facing wiki autocomplete; `KnowledgeExportPanel` chỉ per-item, không vault roundtrip; `ItemSuggestionPanel` manual proposal, không AI provider thực. **Không sửa API/schema không cần thiết** để làm đúng UX.

**Thứ tự làm:** AGENTS + [INDEX](workstreams/notes-ux-20261120/INDEX.md) + [ma trận G00](workstreams/notes-ux-20261120/G00-FEATURE-TRACEABILITY.md) trước khi AI code; branch từ HEAD PR57 còn OPEN; API/stylesheet/editor chung phải được G00 tích hợp tránh concurrent conflict; bảo toàn UUID/Source/Asset/CaptureEvent, Drive, phiên bản và rollback.