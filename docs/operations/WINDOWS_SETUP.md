# Chạy trên Windows

Mở [Kho Tri Thức](http://127.0.0.1:8009/) trên chính máy Windows đã cài ứng dụng. Bản cài dùng Python 3.13 và PostgreSQL 18. Node.js 24 dùng để dựng giao diện. Xem [phiên bản đã chạy và kết quả kiểm tra](../CURRENT_STATE.md).

Mã ứng dụng nằm ở `%LOCALAPPDATA%\KhoTriThuc\source`. Cấu hình, dữ liệu PostgreSQL và các tệp đang chờ nằm trong `%LOCALAPPDATA%\KhoTriThuc\runtime`. Giữ nguyên thư mục này khi đổi phiên bản. Khi cập nhật mã trong thư mục làm việc khác, bản Windows vẫn chạy mã trong `source` cho đến khi được cập nhật và khởi động lại.

## Đăng nhập và kết nối Google Drive

1. Mở [Cài đặt](http://127.0.0.1:8009/#/cai-dat) trên máy chạy ứng dụng. Nếu thấy **Đăng nhập**, hãy dùng tài khoản **Kho Tri Thức**. Chỉ nhập mật khẩu Google trên trang của Google.
2. Nếu chưa đổi mật khẩu ban đầu, nhấn **Windows + R**, nhập `%LOCALAPPDATA%\KhoTriThuc\runtime\initial-login.txt` rồi nhấn **Enter**. Dùng tên ở dòng `Username` và mật khẩu ở dòng `Password`. Giữ riêng tệp này.
3. Đăng nhập xong, ứng dụng tự mở **Cài đặt**. **Google Drive** là mục đầu tiên. Nếu đang ở trang khác, chọn **Cài đặt** trên thanh menu hoặc **Điều hướng → Cài đặt** khi cửa sổ hẹp.

| Trạng thái trên màn hình | Cách xử lý |
| --- | --- |
| **Cần kết nối lại** | Bấm **Kết nối lại**, chọn đúng tài khoản Google đã dùng để lưu tệp và cấp quyền. |
| **Chưa kết nối** | Bấm **Kết nối Google Drive** để cấp quyền lần đầu. |
| **Đã kết nối** | Thử mở một tệp cũ. Nếu mở được, không cần bấm **Kết nối lại**. |
| **Chưa cấu hình Google Drive trên máy chủ** | Chưa có nút kết nối. Xem [cách cấu hình trên máy chủ](#cấu-hình-google-drive). |

Hoàn tất trong cùng một thẻ trình duyệt. Nếu trình duyệt tích hợp không mở được trang Google, hãy mở lại [Cài đặt](http://127.0.0.1:8009/#/cai-dat) trong Chrome hoặc Edge và bắt đầu từ bước đăng nhập Kho Tri Thức. Sau khi cấp quyền, kiểm tra trạng thái **Đã kết nối**.

## Cài đặt lần đầu

Chạy từ thư mục mã nguồn của bản Windows. Lần đầu cần có mạng để tải các gói cài đặt và mô hình tìm kiếm.

```powershell
python tools/windows/launch.py setup
python tools/windows/launch.py start
python tools/windows/launch.py status
```

`setup` cài môi trường Python riêng, build frontend, tạo cluster PostgreSQL 18 riêng trên loopback cổng 54329 và chạy migration. Lệnh cần Git/Node/Python và bộ PostgreSQL 18 tại `C:\Program Files\PostgreSQL\18\bin`. Thư mục runtime được giới hạn ACL cho tài khoản Windows đang chạy. `start` chạy Waitress và hai tiến trình nền ẩn. Một tiến trình nhận công việc thông thường. Tiến trình còn lại tính trước véc-tơ cho **Tìm nguồn khác** với mức ưu tiên CPU thấp hơn. `stop.ps1` kiểm tra executable/command line trước khi dừng PID thuộc ứng dụng.

Xem [cách đăng nhập lần đầu](#đăng-nhập-và-kết-nối-google-drive). Giữ tệp đăng nhập, cấu hình và thông tin cấp quyền ngoài Git.

## Cập nhật theo main

**1. Kiểm tra trước khi dừng.** Mở PowerShell trên máy chạy ứng dụng. Ghi lại phiên bản hiện tại để có thể quay lui.

```powershell
$ktRoot = Join-Path $env:LOCALAPPDATA 'KhoTriThuc'
$ktPython = Join-Path $ktRoot 'venv\Scripts\python.exe'
Set-Location -LiteralPath (Join-Path $ktRoot 'source')
git status --short --branch
git fetch --no-tags origin main
git rev-parse HEAD origin/main
git diff --stat HEAD origin/main
```

Nếu có thay đổi cục bộ hoặc nhánh đang chạy chứa mã chưa được đưa vào `main`, kiểm tra phần chênh lệch trước khi chuyển nhánh. Chờ các lượt tải đang chạy hoàn tất. [Sao lưu và xác minh gói dữ liệu](BACKUP_RESTORE.md) trước khi cập nhật. Giữ tệp gốc và thư mục chờ riêng vì gói cơ sở dữ liệu chỉ lưu thông tin tham chiếu.

**2. Dừng ứng dụng và cập nhật mã.** Thực hiện từng lệnh sau khi bước trước thành công. Nếu chương trình dừng báo sai danh tính tiến trình, kiểm tra lại tiến trình đang giữ cổng 8009 và đường dẫn chương trình. Windows có thể đã cấp lại mã tiến trình cũ cho ứng dụng khác.

```powershell
& .\tools\windows\stop.ps1
git switch main
git merge --ff-only origin/main
git rev-parse HEAD
```

Đối chiếu mã vừa nhận với phiên bản đích. Nếu thay đổi gói phụ thuộc, mô hình, giao diện hoặc có bước nâng cấp cơ sở dữ liệu, xem lại các thay đổi và chạy `setup` khi cần. Với thay đổi chỉ ở mã Python và kiểm thử như lần cập nhật từ `cfc143c` lên `72efbee`, có thể dùng lại môi trường và giao diện đã dựng.

**3. Khởi động và kiểm tra.** Nếu chỉ cần khởi động lại, chạy lệnh dừng ở trên rồi thực hiện bước này.

```powershell
& $ktPython -B tools/windows/launch.py start
& $ktPython -B tools/windows/launch.py status
Invoke-RestMethod -Uri 'http://127.0.0.1:8009/api/v1/health'
```

- Chờ `API 200`, `PostgreSQL running` và `status` bằng `ready`. Đối chiếu tiến trình `worker` trong `runtime\processes.json` với lệnh `manage.py run_worker` đang chạy và dòng `Worker started.` mới trong `runtime\worker.log`. API hoạt động chưa đủ để kết luận tiến trình nền hoạt động.
- Với bản có tính trước véc-tơ, kiểm tra thêm `search-worker` trong `runtime\processes.json`, đối chiếu lệnh `manage.py run_worker --queue deep-search` và nhật ký `runtime\search-worker.log`. Khi tắt [tính trước](LOCAL_SETUP.md#tính-trước-sau-khi-lưu), tiến trình này chờ đến khi dừng. Dùng cùng cờ cấu hình cho API và cả hai tiến trình.
- Mở ứng dụng, tìm một ghi chú có dấu và không dấu, bấm **Tìm nguồn khác**, chọn **Về kết quả ban đầu** rồi mở ghi chú. Nếu cần tạo dữ liệu thử, dùng bản khôi phục riêng. Kiểm tra quyền Drive riêng trong **Cài đặt**.
- Ghi phiên bản thực tế, kết quả đối chiếu dữ liệu, phần chưa thử và bước tiếp theo vào [hiện trạng](../CURRENT_STATE.md). Khi quy trình thay đổi, sửa hướng dẫn này cùng đợt cập nhật.

**Quay lui.** Nếu bản mới không khởi động, giữ nguyên bản sao và thư mục chờ. Xem phần nhật ký mới của API, tiến trình nền và PostgreSQL trong `runtime`. Khi cấu trúc dữ liệu vẫn tương thích, có thể dừng ứng dụng, chuyển về phiên bản đã ghi ở bước 1 và khởi động lại. Nếu cấu trúc đã đổi, thử khôi phục vào cơ sở dữ liệu trống trước khi chuyển sang dùng bản phục hồi.

## Cấu hình Google Drive

Trong Google Cloud project dùng ổn định cho ứng dụng, bật Drive API, khai báo scope `drive.file`, tạo Web OAuth Client với redirect URI chính xác sau.

```text
http://127.0.0.1:8009/api/v1/integrations/drive/callback
```

Tải JSON OAuth client về máy. Gọi lệnh sau với đường dẫn thực của file, rồi dừng và khởi động lại ứng dụng.

```powershell
python tools/windows/launch.py configure-drive --client-file "C:\path\to\client.json"
```

Sau khi khởi động lại, [đăng nhập Kho Tri Thức và kết nối Google Drive](#đăng-nhập-và-kết-nối-google-drive). Các lượt tải lên bị lỗi do thiếu cấu hình sẽ được đưa lại vào hàng đợi khi kết nối thành công.

### Các lần kiểm tra trên Windows

Ngày 13/12/2026, sau khi người dùng cấp lại quyền, ứng dụng đã đọc toàn bộ tệp gốc từ Drive. SHA-256 khớp với danh mục và bản sao trên máy. Chức năng xem từng phần của tệp cũng hoạt động. Lần này không tải tệp mới lên. Xem [kết quả kiểm tra](../CURRENT_STATE.md).

Web OAuth client thật đã được tạo, callback đã đăng ký, scope `drive.file` và tài khoản thử nghiệm đã lưu trong Google Cloud. JSON đã được nạp bằng `configure-drive`; ứng dụng đã build, migrate và khởi động lại thành công. Client secret chỉ nằm trong cấu hình riêng trên Windows.

[Lần thử tải lên trước đây](drive-live-results.json) đã kiểm tra việc tải lên, xác minh, đọc lại và thử lại với cùng tệp TXT tiếng Việt, PNG và PDF. Các tệp mẫu đã được chuyển vào Thùng rác Drive và giao dịch tạo dữ liệu thử đã được hoàn tác. [Video thử](facebook-live-results.json) đã đi qua giao diện, tiến trình nền và Drive, tải lại khớp SHA-256. Vẫn cần kiểm tra tải tệp của người dùng qua giao diện, đổi ứng dụng OAuth, tải tệp lớn, thiết bị Android thật và HTTPS. Bản Windows hiện chỉ phục vụ trên máy cài ứng dụng.

OAuth đang ở trạng thái External/Testing. Refresh token có hạn 7 ngày khi dùng scope Drive, theo [Google OAuth](https://developers.google.com/identity/protocols/oauth2#expiration). Khi hết hạn, mở Cài đặt và Kết nối lại. Chuyển sang Production là bước riêng còn mở trước khi vận hành lâu dài.

Chạy lại bài kiểm tra từ checkout với cấu hình riêng đã cài. Báo cáo chỉ có hash, số byte và kết quả, không có ID tài khoản/file hoặc token.

```powershell
$ktRuntime = Join-Path $env:LOCALAPPDATA 'KhoTriThuc'
$ktConfig = Get-Content -LiteralPath "$ktRuntime\runtime\config.json" -Raw | ConvertFrom-Json
$ktConfig.environment.psobject.Properties | ForEach-Object {
    [Environment]::SetEnvironmentVariable($_.Name, [string]$_.Value, 'Process')
}
& "$ktRuntime\venv\Scripts\python.exe" tools/drive_smoke.py --owner admin --output "$env:TEMP\kt-drive-smoke.json"
```

## Video Facebook công khai

Worker tiếp nhận liên kết trước, rồi chạy `download_video` độc lập với lấy HTML. Downloader `yt-dlp==2026.10.26` ở tiến trình riêng có giới hạn 120 giây/128 MiB, không dùng cookie hoặc đăng nhập Facebook. Bản này hỗ trợ URL HTTPS Facebook dạng `/share/r/...`, `/reel/<số>` và `/watch?v=<số>`, chọn MP4 progressive HD/SD có cả hình và tiếng. Khi không lấy được tệp, liên kết và lịch sử tiếp nhận vẫn còn.

Trước khi tạo Asset, ffprobe xác minh MP4 có video/audio. Tệp được fsync vào staging rồi job upload sẵn có đưa lên Drive và kiểm SHA-256. Retry tái sử dụng Asset/Drive ID, không tạo CaptureEvent mới. Tải được video chưa đồng nghĩa đã có transcript hoặc đã hiểu nội dung.

Transport Drive dùng factory `googleapiclient.http.build_http()` để giao phản hồi `308 Resume Incomplete` cho bộ upload, tránh nhầm thành redirect thiếu Location. Chunk 1 MiB, timeout mỗi request 30 giây, budget upload 360 giây. [Google mô tả upload nhiều chunk và mã 308](https://developers.google.com/workspace/drive/api/guides/manage-uploads).

Công cụ `tools/verify_drive_item.py` tải streaming để đối chiếu SHA-256, kiểm file Drive duy nhất và so fingerprint CaptureEvent với mốc trước thao tác. Nạp biến môi trường runtime như phần Drive smoke ở trên. Ghi baseline trước retry, rồi chạy xác minh sau khi worker hoàn tất. File baseline chỉ có thời điểm, số lượt và fingerprint, không chứa nội dung gốc.

```powershell
$ktPython = Join-Path $env:LOCALAPPDATA 'KhoTriThuc\venv\Scripts\python.exe'
& $ktPython tools/verify_drive_item.py --owner admin --item '<UUID của mục>' --baseline "$env:TEMP\kt-capture-before.json" --record-baseline
# Thử xử lý lại mục trong ứng dụng, chờ worker hoàn tất.
& $ktPython tools/verify_drive_item.py --owner admin --item '<UUID của mục>' --baseline "$env:TEMP\kt-capture-before.json" --output "$env:TEMP\kt-drive-verified.json"
```

Trên Windows cài media tools bằng lệnh đã kiểm chứng sau, từ checkout. Script tải FFmpeg/ffprobe 9.0.2 từ Gyan, kiểm SHA-256 của gói trước khi chạy và ghi đường dẫn vào cấu hình riêng. Binary và giấy phép đi kèm nằm ngoài Git trong `%LOCALAPPDATA%\KhoTriThuc\tools`. Khởi động lại ứng dụng sau cài.

```powershell
powershell -ExecutionPolicy Bypass -File tools/windows/install_ffmpeg.ps1
```

[FFmpeg giới thiệu nhà cung cấp Windows](https://ffmpeg.org/download.html) · [Gói và checksum Gyan](https://www.gyan.dev/ffmpeg/builds/) · [yt-dlp](https://github.com/yt-dlp/yt-dlp)

## Quyết định runtime

Django và một PostgreSQL 18 giữ nguyên vai trò đã chốt. Runtime Windows dùng Waitress WSGI với 8 thread và WhiteNoise cho bản build tĩnh. Waitress hỗ trợ Windows và không yêu cầu server Node khi chạy app. Uvicorn hỗ trợ Windows qua worker spawn khi có nhu cầu ASGI. Gunicorn hướng tới Unix. Đây là lựa chọn vận hành native sau khi người dùng chọn máy Windows, Docker Compose tiếp tục là môi trường CI đã kiểm chứng.

[Waitress](https://docs.pylonsproject.org/projects/waitress/en/stable/) · [Uvicorn deployment](https://www.uvicorn.org/deployment/) · [Gunicorn](https://docs.gunicorn.org/en/stable/) · [Google OAuth Web client](https://developers.google.com/workspace/guides/create-credentials)
