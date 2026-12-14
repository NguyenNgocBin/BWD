# Quản lý hiện vật Đông Sơn

Chức năng cho phép quản trị viên quản lý danh mục hiện vật và quyết định nội dung nào được công bố trên trang Triển lãm. Khách tham quan có thể xem danh mục và chi tiết hiện vật đã xuất bản mà không cần đăng nhập.

## Luồng sử dụng

### Khách tham quan

**Trang chủ → Triển lãm → Danh mục hiện vật → Xem chi tiết**

- Danh mục hiển thị ảnh, tên và loại hiện vật. Mỗi trang có tối đa **4 hiện vật**, với nút **Trang trước**, **Trang sau** và số trang hiện tại.
- Trang chi tiết hiển thị tên, loại, ảnh, niên đại, nơi phát hiện và mô tả. Tóm tắt, nơi lưu giữ, hoa văn, câu hỏi và bản đồ được hiển thị khi có dữ liệu.
- Nút **Về danh mục** đưa khách về mục Danh mục hiện vật trên trang Triển lãm.
- Đường dẫn chi tiết có dạng `hien-vat.html?id=<slug>`. Khi hiện vật bị ẩn hoặc slug không tồn tại, trang hiển thị thông báo **Không tìm thấy hiện vật**.
- Đã nhập bốn hiện vật cũ gồm **Ngọc Lũ**, **Hoàng Hạ**, **Cổ Loa** và **Tân Long**, giữ các slug cũ để liên kết từ trang Tài liệu vẫn mở được.

### Quản trị viên

**Đăng nhập → Cá nhân → Quản lý hiện vật**

Trang quản lý có bảng hiện vật và một form dùng chung cho thao tác thêm, sửa. Form có tên, loại, niên đại, nơi phát hiện, ảnh và mô tả. Sau khi thao tác thành công, bảng tải lại dữ liệu để hiển thị kết quả.

| Thao tác | Hành vi |
|---|---|
| **Thêm** | Tạo hiện vật ở trạng thái **Nháp** và sinh slug từ tên. |
| **Sửa** | Điền dữ liệu của dòng đang chọn vào form. Khi lưu, backend cập nhật nội dung và giữ slug cùng trạng thái hiện tại. |
| **Xuất bản** | Chuyển từ **Nháp** hoặc **Đã ẩn** sang **Đã xuất bản**. Hiện vật xuất hiện trong danh mục của khách. |
| **Ẩn** | Gỡ hiện vật khỏi danh mục công khai. Admin vẫn xem được bản ghi và có thể xuất bản lại. |
| **Xóa bản nháp** | Yêu cầu xác nhận rồi xóa hiện vật đang ở trạng thái **Nháp**. |
| **Xem trang công khai** | Mở trang chi tiết của hiện vật đã xuất bản. |

Backend kiểm tra phiên và quyền `users.is_admin` trên tất cả API quản trị. Yêu cầu chưa đăng nhập nhận `401`. Tài khoản thiếu quyền nhận `403`.

## Lưu ảnh trên Supabase

Quản trị viên có thể chọn tệp **JPG, PNG, WebP hoặc GIF** tối đa **5 MB**, hoặc nhập đường dẫn ảnh `/assets/…` hay URL HTTPS.

1. Khi form có tệp, JavaScript gửi nội dung ảnh đến API tải lên bằng phiên đăng nhập hiện tại.
2. Backend kiểm tra dung lượng, nhận diện định dạng từ các byte đầu và đặt tên theo mã băm SHA-256 của nội dung. Hai tệp giống nhau dùng cùng tên.
3. PostgreSQL lưu tên, loại nội dung và byte ảnh trong bảng `public.artifact_images`. Cột `content` dùng kiểu `bytea`. Bảng bật Row Level Security.
4. API trả `image_url`. Form gửi đường dẫn này cùng thông tin hiện vật qua API tạo hoặc sửa. Bảng `artifacts` lưu đường dẫn.
5. API đọc ảnh công khai chỉ trả tệp khi có ít nhất một hiện vật đã xuất bản đang dùng URL đó.

## Phân trang bằng SQL

Trang Triển lãm gọi `GET /api/v1/artifacts?page=1`. PostgreSQL lọc hiện vật đã xuất bản rồi sắp xếp theo `created_at DESC, id DESC`. Mỗi yêu cầu dùng `LIMIT 4` và `OFFSET = (page - 1) * 4`. Trang 1 lấy vị trí 1–4, trang 2 lấy vị trí 5–8 trong kết quả đã sắp xếp. Một truy vấn `COUNT(*)` tính tổng số bản ghi để API trả `total_pages`.

Phản hồi phân trang gồm `items`, `page`, `page_size`, `total` và `total_pages`. Khi gọi API danh sách mà bỏ tham số `page`, backend trả mảng hiện vật để phần **Khám phá hiện vật khác** trên trang chi tiết dùng được.

## Các endpoint đã có

| Phương thức | Đường dẫn | Chức năng |
|---|---|---|
| GET | `/api/v1/artifacts` | Danh sách hiện vật đã xuất bản. Hỗ trợ tham số `page`. |
| GET | `/api/v1/artifacts/{slug}` | Chi tiết hiện vật đã xuất bản. |
| GET | `/api/v1/artifacts/images/{filename}` | Trả ảnh tải lên đang được một hiện vật đã xuất bản sử dụng. |
| GET | `/api/v1/admin/artifacts` | Danh sách quản trị ở mọi trạng thái. |
| POST | `/api/v1/admin/artifacts` | Tạo bản nháp. |
| POST | `/api/v1/admin/artifacts/images` | Tải ảnh và nhận đường dẫn ảnh. |
| PUT | `/api/v1/admin/artifacts/{artifact_id}` | Cập nhật thông tin hiện vật. |
| PATCH | `/api/v1/admin/artifacts/{artifact_id}/status` | Xuất bản, ẩn hoặc xuất bản lại. |
| DELETE | `/api/v1/admin/artifacts/{artifact_id}` | Xóa bản nháp. Thành công trả `204`. |

## Mã nguồn chính

- [Module FastAPI hiện vật](../../../../apps/api/museum_api/modules/artifacts/) gồm router, controller, service, repository và xử lý ảnh. Luồng backend đi từ **Route → Controller → Service → Repository → PostgreSQL**.
- [Trang quản lý](../../../../apps/web/pages/quan-ly-hien-vat.html), [JavaScript quản trị](../../../../apps/web/scripts/features/artifact-admin.js) và [CSS quản trị](../../../../apps/web/styles/pages/artifact-admin.css).
- [Trang Triển lãm](../../../../apps/web/pages/trienlam.html), [JavaScript danh mục](../../../../apps/web/scripts/features/artifact-catalog.js) và [trang chi tiết](../../../../apps/web/pages/hien-vat.html).
- [Schema bảng ảnh](../../../../apps/api/museum_api/infrastructure/database/artifact_image_schema.sql) và [SQL nhập hiện vật cũ](../../../../apps/api/scripts/seed_legacy_artifacts.sql).

## Kiểm tra và demo

Đã kiểm tra API với PostgreSQL trên Supabase cho các thao tác CRUD, đổi trạng thái, tải ảnh và truy cập công khai. Bài kiểm tra phân trang với 6 hiện vật đã xuất bản trả 4 mục ở trang 1 và 2 mục ở trang 2. Luồng dựng danh mục và chuyển trang đã qua kiểm tra JavaScript mô phỏng.

Để demo trên trình duyệt, đăng nhập admin và tạo một hiện vật có ảnh. Xác nhận bản nháp hiện trong bảng quản lý. Xuất bản, mở danh mục ở một cửa sổ ẩn danh và bấm **Xem chi tiết**. Sau đó ẩn hiện vật và tải lại trang công khai để kiểm tra thẻ đã biến mất và URL chi tiết báo không tìm thấy. Dùng một bản nháp riêng để demo thao tác xóa.

### Lưu ý khi dùng database mới

Bảng `artifacts` và cột `users.is_admin` đã được tạo trực tiếp trên Supabase đang dùng. Khi chuyển sang database khác, cần tạo hai phần này trước khi dùng chức năng. Schema bảng ảnh đã được nối vào bước khởi tạo database của repo. SQL nhập hiện vật cũ chạy sau khi có bảng `artifacts` và giữ các bản ghi đã tồn tại theo slug.
