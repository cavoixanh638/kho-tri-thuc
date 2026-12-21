# Sao lưu và khôi phục PostgreSQL

Đã chạy các bước dưới đây với PostgreSQL 18.4, Python 3.13 và PowerShell trên Windows, trên cơ sở dữ liệu thử riêng với dữ liệu tổng hợp.

## Tạo gói và xác minh bản sao

**Khi nâng cấp để có lịch sử gửi tệp** hãy sao lưu trước khi chạy `ingestion.0003_file_capture`. Gói v5 đã lưu các lượt tiếp nhận. Sau khi khôi phục vào cơ sở dữ liệu trống, so sánh thêm mã lượt gửi, mã mục, tên tệp và giờ nhận của một tệp mới. Xác minh riêng bản gốc trên Drive và giữ thư mục tệp chờ nếu còn tác vụ dở dang. Bản sao PostgreSQL không chứa các tệp đó.

Chỉ hạ về `ingestion.0002` khi chưa có lượt gửi loại `file`. Nếu đã có, thao tác sẽ dừng để bảo vệ lịch sử. Giữ cơ sở dữ liệu hiện tại và thử bản sao trước nâng cấp trên cơ sở dữ liệu khác. Đối chiếu mọi thay đổi phát sinh trước khi cân nhắc chuyển lại. Không xóa biên nhận để ép hạ phiên bản.

Dùng Python 3.11 trở lên. Khi chạy native, đặt `psql`, `pg_dump` và `pg_restore` PostgreSQL 18 trên PATH. Đặt `PGHOST`, `PGPORT`, `PGUSER` và `PGDATABASE` cho kết nối nguồn. Dùng cơ chế xác thực libpq của môi trường. Chọn `$ktBundle` là một đường dẫn mới có thư mục cha đã tồn tại, và `$ktCopy` là một đường dẫn mới trên nơi lưu ngoài Drive.

```powershell
python tools/backup/backup.py create $ktBundle
Copy-Item -LiteralPath $ktBundle -Destination $ktCopy -Recurse
python tools/backup/backup.py verify $ktCopy
```

`create` lấy dump và JSON từ cùng một snapshot PostgreSQL. Thư mục gói được công bố sau khi đủ ba tệp `database.dump`, `manifest.json` và `SHA256SUMS`. `verify` đọc bản sao cục bộ, kiểm tra SHA-256 của cả hai tệp và định dạng manifest. Gói chứa nội dung người dùng và dump chứa dữ liệu xác thực Django đã băm. Giới hạn quyền đọc thư mục gói và lưu toàn bộ gói khi sao chép.

Gói mới dùng phiên bản 5. Công cụ vẫn đọc được các gói phiên bản 1 đến 4. Phiên bản 3 có 15 nhóm dữ liệu. Phiên bản 4 bổ sung thông tin về thư mục chính và ghi chú cha, bộ lọc đã lưu và trích dẫn. Phiên bản 5 có 18 nhóm, gồm cả danh sách chủ đề bị loại trừ. Một số trường JSON chi tiết của Source, DerivedContent và Job chỉ có trong tệp dump. Gói không chứa thông tin cấp quyền Drive hay phiên đăng nhập Django.

**Sao lưu tệp gốc khi có thể mất mạng.** Gói cơ sở dữ liệu lưu mã tham chiếu tới Drive. Muốn khôi phục cả nội dung khi không có mạng, cần lưu thêm bản sao tệp gốc ở thư mục riêng ngoài vùng đồng bộ. Tìm tệp bằng `storage_locations.provider_file_id` và nối `storage_locations.asset_id` với `assets.id` trong cùng bản sao lưu. Nếu dùng bản đồng bộ trên máy, hãy bảo đảm có thể đọc toàn bộ tệp. So sánh số byte và SHA-256 với `assets.size` và `assets.sha256`, rồi kiểm tra lại bản vừa sao chép. Chỉ trùng tên và dung lượng thì chưa đủ.

Khi mất mạng trong lúc tải lên, giữ nguyên thư mục chờ. Sau khi kết nối lại, ứng dụng kiểm tra mã tệp đã cấp trước khi thử gửi tiếp. Nếu Drive chưa cung cấp SHA-256, ứng dụng đọc lại toàn bộ tệp theo từng phần tối đa 4 MiB và so sánh phiên bản trước và sau khi đọc. Nếu chưa xác minh được, không xóa bản tạm. Lệnh đối soát chỉ đọc thông tin tệp nên có thể báo `content_unverified` dù phiên bản vẫn như cũ.

## Khôi phục vào cơ sở dữ liệu mới

Dùng gói do mình tạo và tên đích mới trong `$ktTarget`. Đặt các biến kết nối libpq cho máy đích PostgreSQL 18 trước khi chạy từ thư mục gốc repo.

```powershell
createdb --no-password --maintenance-db=postgres --template=template0 --encoding=UTF8 $ktTarget
python tools/backup/backup.py restore $ktCopy --target-db $ktTarget
```

`restore` kiểm tra gói và xác nhận cơ sở dữ liệu đích còn trống. Công cụ khôi phục và đối chiếu toàn bộ các nhóm dữ liệu với `manifest.json` **trong cùng một giao dịch**. Chỉ khi kết quả khớp, PostgreSQL mới ghi nhận thay đổi. Tệp `database.dump` chứa cấu trúc và dữ liệu. Tài khoản thực hiện khôi phục sở hữu các đối tượng vừa tạo.

Nếu đối chiếu thất bại, lệnh trả mã 1 và giao dịch được hoàn tác. Kiểm tra nguyên nhân và xác nhận cơ sở dữ liệu đích trống trước khi thử lại. Nếu chỉ khôi phục thử, giữ nguyên cấu hình của ứng dụng đang chạy. Khi thực sự chuyển sang bản khôi phục, đăng nhập lại và kết nối Google Drive bằng tài khoản và ứng dụng OAuth có quyền đọc các tệp cũ.

### Tạo lại chỉ mục tìm sâu nếu cần

Gói PostgreSQL giữ văn bản đã trích, tọa độ và trạng thái công việc. Mô hình và thư mục `deep-search-cache` ở ngoài gói. Việc đã mang trạng thái `done` có thể thiếu tệp đệm sau khi chuyển máy. Sau khi đối chiếu dữ liệu và xác nhận ứng dụng đang trỏ đúng bản khôi phục, có thể dùng [lệnh `prepare_deep_index`](LOCAL_SETUP.md#nút-tìm-nguồn-khác) với mô hình cục bộ để tạo lại. Trên Windows, `tools/windows/launch.py setup` có bước này khi bật mô hình. Khi thử khôi phục, dùng thư mục đệm riêng cho bản thử.

Tìm mặc định vẫn dùng văn bản trong PostgreSQL. Muốn kiểm tra tìm sâu, thử một tài liệu có trang hoặc mốc thời gian đã biết, mở ghi chú và đối chiếu với phiên bản tệp tương ứng. Tạo lại chỉ mục không tải lại bản gốc từ Drive và không bổ sung chữ cho các trang chưa trích được.

## Bằng chứng và giới hạn

Ngày 13/12/2026 trên Windows, đã kiểm tra gói v3, khôi phục vào cơ sở dữ liệu trống và chạy 7 bước nâng cấp. Cả 15 nhóm dữ liệu cũ đều khớp. Đã tạo gói v5 sau khi nâng cấp và khôi phục vào một cụm PostgreSQL 18 riêng. Cả 18 nhóm đều khớp. Tệp đã lưu riêng được đọc lại từ bản sao cục bộ và đối chiếu SHA-256 với dữ liệu đã khôi phục.

Trong lần [cập nhật Windows sau PR #103](../CURRENT_STATE.md), đã tạo gói v5 mới trước khi dừng ứng dụng. Sau khi khởi động lại, cả dữ liệu trên máy lẫn bản khôi phục thử đều khớp 18/18 nhóm trong gói này. Cả hai lần khôi phục đều dùng bản sao tệp gốc trên máy.

Sau khi người dùng [cấp lại quyền Google Drive](WINDOWS_SETUP.md#đăng-nhập-và-kết-nối-google-drive), ứng dụng đã đọc lại toàn bộ tệp từ Drive trong một lần kiểm tra riêng. SHA-256 khớp với danh mục và bản sao cục bộ. Không tải tệp mới lên trong lần kiểm tra này.

Lệnh dưới đây chạy bộ kiểm thử sao lưu trên một cụm PostgreSQL 18 riêng, sau khi đã cài các gói Python của máy chủ và đặt thông số kết nối cho môi trường thử. Bộ kiểm thử tự tạo và dọn các cơ sở dữ liệu mang tên ngẫu nhiên.

```powershell
$env:KT_BACKUP_TEST='1'
python -m unittest discover -s tools/backup -v
```

Test dùng adapter Drive với client giả để kiểm tra mở đường dẫn của ID được khôi phục. Flag `--compose` đặt trước động từ CLI và dùng bộ công cụ trong service `db` của repo. Đường Compose create/verify/restore đã PASS trong CI [#44339513395](https://github.com/cavoixanh638/kho-tri-thuc/actions/runs/44339513395). Upload/tải lại backup Drive và mở/tải lại tệp gốc thật đã **PASS** ngày 19/11/2026, xem [báo cáo live](backup-live-results.json).

Khi chuyển host cùng lúc có upload đang chờ, giữ cả volume staging hoặc hoàn tất các lượt upload trước khi chuyển. Gói dump lưu bản ghi công việc; byte chưa xác minh vẫn thuộc staging của host nguồn.

## Kiểm chứng Drive thật và chuyển host cùng OAuth client

Đã bổ sung `tools/backup/drive_bundle.py` và runner `tools/backup/live_recovery.py`. Bản chuẩn bị đã qua kiểm thử với PostgreSQL 18.4 thử riêng và Drive mô phỏng. [Báo cáo chuẩn bị](backup-recovery-readiness.json) tách kết quả đó với thao tác dịch vụ thật còn chờ xác nhận.

Sau khi chủ dữ liệu xác nhận việc gửi bản sao lên Drive, công cụ thực hiện lần lượt các bước dưới đây.

1. Lấy snapshot chỉ đọc của database Windows đang chạy, tạo dump/manifest nhất quán và một bản sao cục bộ ngoài Drive sync.
2. Đóng gói ba tệp thành ZIP, giữ receipt chứa ID Drive trong thư mục riêng trên máy. Tạo một tệp bất biến dưới `Kho Tri Thuc/System_Backups` bằng upload resumable, giữ ID khi retry và kiểm checksum.
3. Tải ZIP từ Drive, kiểm SHA-256 và định dạng archive, phục hồi gói đã tải vào một database PostgreSQL mới có tiền tố `kt_recovery_`. Runner không dừng ứng dụng hoặc phục hồi đè lên database nguồn.
4. Đối chiếu đủ số nhóm dữ liệu theo phiên bản của gói và xác nhận bảng cấp quyền Drive cùng bảng phiên đăng nhập đều trống. Dùng quyền hiện có để mở tệp theo mã đã khôi phục và đối chiếu SHA-256 của toàn bộ nội dung tải lại. Hoàn tác thay đổi thời điểm xác minh trong cơ sở dữ liệu thử.
5. Ghi báo cáo đã khử thông tin riêng chỉ gồm số lượng, số byte, hash và kết quả. Dump, manifest, archive, ID Drive và receipt nằm ngoài Git. Gốc media trên Drive giữ nguyên.

Payload sao lưu có thể chứa ghi chú, URL, lịch sử tiếp nhận, metadata, nhóm và dữ liệu xác thực Django đã băm. OAuth token và Django session được loại. Lần chuẩn bị bị cơ chế tự duyệt quyền từ chối do thiếu xác nhận payload/nơi nhận. Sau khi người dùng xác nhận rõ ngày 19/11/2026, runner `760be80` đã chạy thật và PASS: ZIP 94.495 byte, retry cùng ID, readback SHA-256 đúng, restore đủ 14 collection vào database tạm mới, OAuth/session đều 0. Tệp MP4 gốc 18.394.669 byte cũng tải lại khớp SHA-256 từ mapping đã restore. Database production chỉ đọc.

Lần thử Drive ngày 19/11/2026 dùng gói cũ với 14 nhóm dữ liệu. Khi đó chưa có nhóm người dùng hay ghi chú có nội dung để đối chiếu. Những trường hợp này được thử bằng dữ liệu mẫu riêng. Lần thử dùng cùng máy Windows và cùng ứng dụng OAuth. Chưa thử đổi dự án Google hoặc khôi phục sau khi mất máy.

Lệnh dưới đây mô tả **đường chạy đã kiểm trên dữ liệu thật**. Chọn `$ktAuditRoot` là đường dẫn mới dưới `%LOCALAPPDATA%\KhoTriThuc\backups`, đặt biến `KT_BACKUP_AUDIT_PASSWORD` cho cluster thử riêng nếu cần. Các tham số mặc định của cluster thử là loopback cổng 62224 và role `kt_dev`.

```powershell
& "$env:LOCALAPPDATA\KhoTriThuc\venv\Scripts\python.exe" tools/backup/live_recovery.py `
    --runtime-config "$env:LOCALAPPDATA\KhoTriThuc\runtime\config.json" `
    --work-dir $ktAuditRoot --report $ktReport --target-db $ktTarget
```

Thư mục runtime ứng dụng đã có ACL riêng trên Windows. Đặt backup và receipt bên trong thư mục riêng đó. Bản sao cục bộ trên cùng máy giúp khôi phục khi Drive không khả dụng, nhưng chưa bảo vệ trước mất cả máy. Khi chuyển máy, OAuth refresh token không đi theo dump; phải kết nối lại cùng client/project và tài khoản được quyền đọc các ID gốc. Chưa kiểm đổi client/project hoặc phục hồi từ một máy vật lý khác.

Lượt này ban đầu tạo trong thư mục công cụ tạm ngoài Drive sync, sau đó đã sao chép
vào `%LOCALAPPDATA%\KhoTriThuc\backups\live-recovery-20261119` và kiểm SHA-256 cả
12 file. Dump/manifest/archive/receipt không đưa lên GitHub; báo cáo chỉ số lượng,
hash và trạng thái ở GitHub. Backup đã nằm trên Drive `System_Backups`.
