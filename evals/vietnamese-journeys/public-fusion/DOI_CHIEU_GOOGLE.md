# Đối chứng với Google Cloud Agent Search

Ngày 04/12/2026, phép thử miễn phí bằng ô tìm tệp trên web của Google Drive đã chấm đủ 1.000 câu trên cùng 940 ghi chú. Trong 20 câu bản thử tìm sâu còn trượt, Drive tìm thêm 0 câu khi nhận nguyên câu hỏi và 1 câu khi chương trình tự chọn một từ khóa. [Kết quả tìm kiếm Google Drive](GOOGLE_DRIVE_MIEN_PHI.md)

Ngày 03/12/2026, phép đo Google Cloud Agent Search ở trạng thái **NOT_RUN**. Đã gửi 0 truy vấn và nhập 0 ghi chú vào Agent Search. Dự án thử đã được tạo. Google Cloud yêu cầu bật Cloud Billing trước khi cho kích hoạt Discovery Engine API. Phiên kiểm tra chưa có tài khoản thanh toán có quyền liên kết với dự án. Dữ liệu và mã chấm đã sẵn sàng trên máy. [Điều kiện thiết lập Google Cloud](https://docs.cloud.google.com/generative-ai-app-builder/docs/try-enterprise-search#before_you_begin)

| Cách tìm | Top 1 | Top 3 | Top 5 | Vẫn có kết quả khi thiếu nguồn |
|---|---:|---:|---:|---:|
| Bộ ghép Kho Tri Thức–QLVB tìm trên toàn kho, mở đủ năm gợi ý | 871/940 | 907/940 | 911/940 | 60/60 |
| Bản mới đọc thêm, chỉ dùng tiêu đề và nội dung | 871/940 | 907/940 | 916/940 | 60/60 |
| Google Cloud Agent Search Standard trên cùng bộ dữ liệu | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| Bản mới được dùng thêm từ trong đường dẫn của trang gốc | 871/940 | 907/940 | 920/940 | 60/60 |

Thiết kế phép đo cho hai hệ nhận cùng 940 ghi chú và cùng 1.000 câu tiếng Việt. Đầu vào của Google Cloud Agent Search gồm mã tài liệu, tiêu đề và toàn bộ nguyên văn ghi chú. Mỗi yêu cầu tìm chỉ gửi câu hỏi gốc, mã ngôn ngữ `vi` và giới hạn năm kết quả. Mã ghi chú đúng và nhãn của 60 câu thiếu tài liệu nằm trong tệp chấm cục bộ. **916/940 là mốc bản mới dùng cùng trường dữ liệu với Google Cloud Agent Search.** Mốc 911 dùng để đối chiếu bao nhiêu trong 29 ca trượt ban đầu được Google Cloud Agent Search tìm lại. Mốc 920 cho biết app có thể đạt đến đâu khi còn biết địa chỉ trang gốc. Cả hai hệ đều được chấm theo ghi chú do nguồn công bố để nhận diện cả trường hợp Google và app cùng trượt. [Phép đo bằng câu hỏi gốc](TIM_LAI_29.md) · [Discovery Engine `servingConfigs.search`](https://docs.cloud.google.com/generative-ai-app-builder/docs/reference/rest/v1/projects.locations.collections.engines.servingConfigs/search)

Sử dụng phiên bản Standard theo bảng giá General. Google vận hành xếp hạng ngữ nghĩa tích hợp trong phiên bản này. Lượt đo gọi `search`, yêu cầu danh sách tài liệu và giữ cấu hình xếp hạng mặc định. Bảng giá công khai ghi 1,50 USD cho 1.000 truy vấn Standard khi tính theo đơn giá, 10.000 truy vấn thử miễn phí mỗi tài khoản mỗi tháng và hạn mức lưu chỉ mục miễn phí 10 GiB mỗi tháng. Chi phí thực tế phụ thuộc hạn mức đã sử dụng của tài khoản thanh toán. [Giới thiệu công cụ tìm kiếm](https://docs.cloud.google.com/generative-ai-app-builder/docs/about-generic-search) · [Bảng giá Agent Search](https://cloud.google.com/generative-ai-app-builder/pricing)

## Chuẩn bị bộ thử trên máy

Chạy từ thư mục gốc repo. Dựng `corpus.json` theo [hướng dẫn bộ 1.000 câu](../public-1000/README.md) trước khi xuất. Trình xuất kiểm tra SHA-256 của bộ đã khóa và xác minh 940 mã ghi chú đúng bằng hợp của các mã nguồn được chấp nhận.

```powershell
$script = 'evals/vietnamese-journeys/public-fusion/google_reference.py'
$corpus = 'DUONG_DAN_DEN_CORPUS_1000_JSON'
$bundle = 'DUONG_DAN_NGOAI_REPO/google-reference'
python $script export --corpus $corpus --bundle $bundle
python $script verify --bundle $bundle
```

- `documents.ndjson` chứa 940 đối tượng `Document` với `id`, `structData.title` và `structData.text`. Đây là dữ liệu lệnh `import` gửi đến Google.
- `queries.ndjson` chứa 1.000 câu nguyên văn và mã theo thứ tự `q-0001` đến `q-1000`. Lệnh `search` gửi câu hỏi từng lượt.
- `gold.local.ndjson` ánh xạ mã theo thứ tự về mã ca gốc và danh sách nguồn chấp nhận. Giữ tệp này trên máy để chấm.
- `schema.json` đánh dấu cả tiêu đề và nội dung là trường có thể tìm kiếm, ánh xạ lần lượt vào `title` và `description` của Google.
- `manifest.json` ghi số dòng, dung lượng và SHA-256 của từng tệp, cùng SHA-256 bộ gốc.

## Chạy sau khi có Cloud Billing

Bật `discoveryengine.googleapis.com` trong dự án có billing và đăng nhập Google Cloud CLI với quyền Discovery Engine phù hợp. Tạo app và data store dành riêng cho phép đo. Lệnh `provision` có thể dùng lại tài nguyên trùng mã khi cấu hình và lược đồ đều khớp. Lệnh `import` kiểm tra dữ liệu hiện có, gửi phần còn thiếu theo lô tối đa 100 ghi chú, theo dõi từng thao tác và kiểm lại toàn bộ tập mã cùng nội dung lưu. [Thiết lập xác thực local](https://docs.cloud.google.com/docs/authentication/set-up-adc-local-dev-environment) · [Tạo data store](https://docs.cloud.google.com/generative-ai-app-builder/docs/create-data-store-es) · [Quy tắc trường tìm kiếm](https://docs.cloud.google.com/generative-ai-app-builder/docs/configure-field-settings) · [API nhập tài liệu](https://docs.cloud.google.com/generative-ai-app-builder/docs/reference/rest/v1/projects.locations.collections.dataStores.branches.documents/import)

```powershell
$project = 'THAY_BANG_PROJECT_ID'
$storeId = 'kt-search-reference-vi'
$engineId = 'kt-search-standard-vi'
$env:GOOGLE_CLOUD_QUOTA_PROJECT = $project
$collection = "projects/$project/locations/global/collections/default_collection"
$store = "$collection/dataStores/$storeId"
$config = "$collection/engines/$engineId/servingConfigs/default_search"
$results = Join-Path $bundle 'google-top5.local.ndjson'
$baseline = 'evals/vietnamese-journeys/public-fusion/wide-replay.zip'
python $script provision --bundle $bundle --project $project --store-id $storeId --engine-id $engineId
python $script import --bundle $bundle --store $store
python $script search --bundle $bundle --store $store --serving-config $config --out $results
python $script score --bundle $bundle --results $results --baseline $baseline --app-study evals/vietnamese-journeys/public-fusion/context-replay.zip
```

Lệnh `search` kiểm tra app Standard, data store duy nhất và lược đồ đã định. Lệnh đọc trạng thái tài liệu cho đến khi đủ 940 ghi chú có thời điểm lập chỉ mục, tối đa 15 phút mặc định. Nếu Google báo lỗi lập chỉ mục, lệnh dừng và báo mã tài liệu cùng mã lỗi để kiểm tra. Chạy lại sau khi data store lập chỉ mục xong nếu hết thời gian chờ. [Trạng thái lập chỉ mục trong API `Document`](https://docs.cloud.google.com/generative-ai-app-builder/docs/reference/rest/v1/projects.locations.collections.dataStores.branches.documents#IndexStatus)

Mã lấy token từ `gcloud auth print-access-token` và làm mới khi Google báo hết hạn. Nếu tự cấp token qua `GOOGLE_OAUTH_ACCESS_TOKEN`, đặt giá trị mới trước khi chạy tiếp. Mỗi phản hồi hợp lệ được ghi vào tệp ngay khi nhận. Khi chạy lại cùng tệp và cùng mã cấu hình, lệnh bỏ qua các truy vấn đã ghi thành công và khôi phục dòng cuối nếu lần ghi trước bị ngắt. Một lượt bị ngắt trước khi ghi được phản hồi có thể phải gửi lại. Tệp phản hồi và biên nhận cấu hình nằm ngoài repo.

Lệnh `score` chỉ chấm khi đủ 1.000 phản hồi và toàn bộ mã kết quả thuộc tập 940 ghi chú. Các chỉ số gồm số câu có đúng nguồn trong Top 1/3/5, MRR@5 trên 940 câu có nguồn và số trong 60 câu thiếu nguồn vẫn nhận kết quả. Nếu có thời gian ghi nhận từ lượt tìm, lệnh báo p50 và p95 theo thứ hạng phần trăm của các thời gian đã sắp xếp.

Với `--baseline`, lệnh đọc `expanded-results-1000.json` trực tiếp trong gói `wide-replay.zip`, kiểm tra SHA-256 và ghép bằng mã câu gốc. Báo cáo ghi số câu cả hai hệ cùng tìm đúng, số cùng trượt, các ca app trượt mà Google tìm đúng và các ca app tìm đúng mà Google trượt. Phép kiểm tra cục bộ đưa cùng một tệp đối chiếu vào hai phía cho 911 câu cùng đúng, 29 câu cùng trượt và 0 câu đổi kết quả. [Mã kiểm tệp đối chiếu](wide-expanded-1000.json)

Tham số `--app-study` dùng danh sách đã khóa cho cùng 1.000 câu trong lần thử mới. Bộ chấm đọc hai danh sách ứng với mốc 916 và mốc 920, rồi đếm số câu tìm thêm và số câu mất riêng cho từng mốc. [Danh sách và điểm từng câu](context-replay.zip) · [Kết quả của Kho Tri Thức](context-summary-1000.json)

Kiểm tra cục bộ bằng phản hồi giả lập đã xác minh quy trình nhập, điều kiện đợi lập chỉ mục, việc chạy tiếp và công thức chấm. Điểm và thời gian phản hồi của Google Cloud Agent Search sẽ được ghi khi phép thử chạy được.
