# Báo cáo review xác thực JWT và đăng nhập Google

**Dự án** Đông Sơn Digital Museum

**Ngày đối chiếu** 03/12/2026

**Phạm vi** Đăng ký, đăng nhập, vòng đời phiên, Google, xác minh email và khôi phục mật khẩu.

## 1. Kiến trúc và dữ liệu

Frontend HTML/JavaScript gọi `/api/v1/auth` qua FastAPI. Bản bàn giao xác thực ban đầu chạy FastAPI và Flask cùng tiến trình. Worktree được đối chiếu cho báo cáo này đã chuyển cả game, tiến độ, bảng xếp hạng và chatbot sang FastAPI. Entry point hiện tại là `asgi:app`.

Các API cần đăng nhập lấy danh tính từ JWT và phiên trong PostgreSQL. Route lưu điểm lấy `users.id` từ danh tính đã xác thực. Điểm, lịch sử chơi và hồ sơ tiếp tục thuộc về ID đó dù người dùng đăng nhập bằng mật khẩu hay Google. [Điểm vào FastAPI](../../apps/api/asgi.py) · [Hợp đồng API](../architecture/api-contract.md)

| Dữ liệu | Nội dung lưu |
|---|---|
| `users` | Tài khoản, trạng thái xác minh email và hash mật khẩu nếu người dùng có mật khẩu |
| `auth_sessions` | ID phiên, ID tài khoản, hash refresh token hiện hành, hạn tuyệt đối và thời điểm thu hồi |
| `auth_spent_refresh_tokens` | Hash refresh token đã tiêu thụ, dùng để phát hiện token cũ bị tái sử dụng |
| `auth_identities` | Ánh xạ khóa `(provider, subject)` tới `users.id` |
| `auth_google_flows` | Trạng thái giao dịch ngắn hạn cho đăng nhập hoặc liên kết Google |
| `auth_account_tokens` và `auth_rate_windows` | Hash mã email một lần và bộ đếm giới hạn tần suất |

[Schema xác thực](../../apps/api/museum_api/infrastructure/database/auth_schema.sql)

## 2. Đăng nhập và vòng đời phiên

```mermaid
sequenceDiagram
    participant Web as Trình duyệt
    participant API as FastAPI
    participant DB as PostgreSQL

    Web->>API: POST /api/v1/auth/login
    API->>DB: Kiểm tra tài khoản và tạo phiên
    API-->>Web: Access JWT trong JSON và refresh cookie HttpOnly

    Web->>API: GET /api/v1/auth/me với Bearer JWT
    API->>DB: Kiểm tra phiên theo sub và sid
    API-->>Web: Hồ sơ tài khoản

    Web->>API: POST /api/v1/auth/refresh với cookie
    API->>DB: Khóa phiên, tiêu thụ token cũ và lưu hash token mới
    API-->>Web: Access JWT và refresh cookie mới
```

- **Mật khẩu.** Tài khoản tạo bằng email và mật khẩu phải xác minh email trước lần đăng nhập đầu tiên. Mật khẩu mới được băm bằng Argon2id. Hash bcrypt cũ vẫn xác thực được và có thể được nâng cấp sau khi đăng nhập. Trường hợp chạm ngưỡng cắt 72 byte của bcrypt giữ hash cũ để tránh thay đổi mật khẩu hiệu lực.
- **Access JWT.** Backend ký HS256 với `JWT_SECRET`, kiểm tra chữ ký, thuật toán, `iss`, `aud`, `iat` và `exp`. `sub` là ID tài khoản và `sid` là ID phiên. Token có hạn tối đa **10 phút**, chỉ giữ trong bộ nhớ JavaScript và gửi qua `Authorization: Bearer`. Mã frontend dọn `authToken` và `authUser` cũ khỏi cả hai vùng Web Storage.
- **Refresh.** Cookie `HttpOnly` có phạm vi `/api/v1/auth`, dùng `SameSite=Lax` và bật `Secure` trên production. Phiên không ghi nhớ có hạn tuyệt đối **12 giờ** và dùng session cookie. Phiên ghi nhớ có hạn tối đa **30 ngày**. Refresh giữ nguyên hạn tuyệt đối của phiên.
- **Nhiều tab và replay.** PostgreSQL khóa bản ghi phiên để mỗi refresh token chỉ cấp token mới một lần. Request dùng lại token trong cửa sổ 5 giây nhận `409`. Nếu token đã dùng xuất hiện sau cửa sổ này, hệ thống thu hồi phiên. Trình duyệt điều phối refresh giữa các tab bằng Web Locks khi có và chỉ tự gửi lại yêu cầu đọc khi access JWT hết hạn.
- **Đăng xuất.** `POST /logout` thu hồi phiên hiện tại. `POST /logout-all` thu hồi mọi phiên của tài khoản. Vì API kiểm tra trạng thái phiên trong PostgreSQL, JWT đã sao chép bị từ chối sau khi phiên bị thu hồi, kể cả khi `exp` của JWT vẫn còn hiệu lực. Các yêu cầu ghi dữ liệu auth kiểm tra `Origin`.

[Mã JWT](../../apps/api/museum_api/modules/auth/tokens.py) · [Xác minh danh tính](../../apps/api/museum_api/modules/auth/identity.py) · [Giao dịch phiên](../../apps/api/museum_api/modules/auth/session_repository.py) · [Quản lý phiên trên frontend](../../apps/web/scripts/shared/auth-ui.js)

## 3. Google và vòng đời tài khoản

| Luồng | Hành vi cần review |
|---|---|
| Google đăng nhập | Authorization Code với PKCE S256. Backend xác minh ID token và ràng buộc callback bằng `state` dùng một lần, cookie trình duyệt và `nonce`. Google token ở phía backend. |
| Google đã liên kết | Đăng nhập theo `(provider, subject)`. Email Google thay đổi vẫn trả về đúng `users.id`. |
| Google lần đầu | Có thể tạo tài khoản nếu Google đã xác minh email và email chưa thuộc tài khoản Đông Sơn. Nếu email trùng, người dùng đăng nhập tài khoản cũ và xác nhận mật khẩu để liên kết từ Hồ sơ. |
| Gỡ Google | Cần xác nhận mật khẩu và giữ được phương thức đăng nhập bằng mật khẩu. Gỡ thành công thu hồi các phiên hiện có. |
| Xác minh email | Mã một lần có hạn **24 giờ**. Migration giữ trạng thái chưa xác minh cho email cũ, đồng thời duy trì khả năng đăng nhập của tài khoản cũ. |
| Quên mật khẩu | Câu trả lời giống nhau cho tài khoản đủ điều kiện và địa chỉ không tồn tại. Tài khoản có mật khẩu và email đã xác minh nhận mã **30 phút**. Reset thành công thu hồi mọi phiên của tài khoản. |
| Thêm mật khẩu cho tài khoản Google | Mã có hạn **15 phút**, gửi tới email đã xác minh và chỉ dùng được trong phiên đã yêu cầu mã. |

Mã email được nhập vào biểu mẫu. URL chỉ xác định màn hình cần mở. PostgreSQL giữ bản băm của mã. Bộ đếm trong PostgreSQL dùng chung giữa các worker, và log auth ghi loại sự kiện, kết quả và ID nội bộ khi có. [Luồng Google](../../apps/api/museum_api/modules/auth/google.py) · [Xử lý mã email](../../apps/api/museum_api/modules/auth/account_tokens.py) · [Cấu hình SMTP](../../apps/api/museum_api/modules/auth/mail.py)

## 4. Bằng chứng kiểm thử

| Lần kiểm tra | Kết quả |
|---|---|
| Worktree ngày 03/12/2026 · Auth/PostgreSQL | **12/12 đạt**. Fixture bcrypt trước migration giữ ID và lịch sử 55 điểm. Lượt 80 điểm ghi đúng người dù payload kèm ID khác. Có kiểm tra JWT sai chữ ký, sai audience, hết hạn và JWT Flask stateless. |
| Worktree ngày 03/12/2026 · Hợp đồng HTTP | **8/8 đạt**. Kiểm tra endpoint và OpenAPI, lỗi Bearer, header cache, CORS preflight và từ chối origin ngoài danh sách. |
| Bàn giao xác thực · Chromium | Đã chạy đăng ký, xác minh email, đăng nhập hai thiết bị, reload ở hai tab, refresh, logout và reset mật khẩu thu hồi mọi phiên. Đã kiểm tra yêu cầu đọc được thử lại một lần và yêu cầu ghi điểm không được tự gửi lại. |
| Bàn giao xác thực · Chromium và dịch vụ giả lập | Đã thử đăng nhập qua OIDC ký RSA giả lập, thêm mật khẩu bằng mã từ SMTP catcher local, rồi đăng nhập bằng mật khẩu và gỡ Google. |

Lệnh chạy lại hai nhóm test từ `apps/api`. Đặt `AUTH_TEST_DATABASE_URL` tới **PostgreSQL thử nghiệm** để các ca tích hợp được thực thi.

```bash
python -m unittest discover -s tests -p test_auth.py -v
python -m unittest discover -s tests -p test_http_contract.py -v
```

[Kiểm thử auth](../../apps/api/tests/test_auth.py) · [Kiểm thử hợp đồng HTTP](../../apps/api/tests/test_http_contract.py)

## 5. Checklist trước khi triển khai

- [ ] **Migration và quay lui.** Dùng `python scripts/init_database.py --auth-only` cho database hiện có. Với database trống, chạy lệnh không có cờ. Phương án quay lui cần đọc được cả bcrypt và Argon2id, đồng thời xử lý tài khoản chỉ có Google. Người dùng còn JWT stateless từ bản Flask cũ cần đăng nhập lại.
- [ ] **Origin và cookie.** Production phục vụ web và `/api/*` trên cùng origin HTTPS. Kiểm tra URL public, `CORS_ORIGINS`, cookie, chính sách proxy và log callback. Dev dùng web cổng 5500 và API cổng 5000.
- [ ] **Google thật.** Cấu hình `GOOGLE_CLIENT_ID` và `GOOGLE_CLIENT_SECRET` ở backend. Redirect URI local là `http://localhost:5000/api/v1/auth/google/callback`. Smoke test trên domain triển khai với tài khoản Google dùng thử.
- [ ] **Email thật.** Cấu hình `AUTH_EMAIL_PROVIDER` và `AUTH_SMTP_*`. Thử giao thư, gửi lại mã và reset trên môi trường đích. Kết quả trong báo cáo dùng SMTP catcher local.

[Biến môi trường mẫu](../../apps/api/.env.example) · [Cách chạy local, triển khai và quay lui](../operations/deployment.md)
