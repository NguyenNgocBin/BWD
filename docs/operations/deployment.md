# Triển khai website Đông Sơn

| Request | Thành phần xử lý |
|---|---|
| HTML, CSS, JavaScript và tài nguyên | Web tĩnh trong `apps/web` |
| `/`, `/health`, `/api/v1/*`, `/docs`, `/openapi.json` | FastAPI qua Uvicorn, điểm vào `apps/api/asgi.py` |

Các router được bảo vệ dùng chung JWT và phiên PostgreSQL. Khi đóng gói API, giữ cả hai schema SQL, kho `knowledge/` và `vector_store/` gồm build được chọn trong `vector_store/chroma_v3/active.json`. Tiến trình Chroma cần quyền ghi vào thư mục làm việc của bản sao build. Web tĩnh phục vụ `/assets/` và giữ đường dẫn `/pages/Map.html`.

Repo này hiện dùng hướng dẫn triển khai Uvicorn và reverse proxy. Cấu hình Vercel và phần định tuyến do môi trường hosting quản lý cần được kiểm tra riêng nếu môi trường đích sử dụng Vercel.

## Chạy local

Tại `apps/api`, sao chép [`.env.example`](../../apps/api/.env.example) thành `.env`, điền `DATABASE_URL` và sinh `JWT_SECRET` ngẫu nhiên tối thiểu 32 byte. `JWT_ISSUER` và `JWT_AUDIENCE` mặc định lần lượt là `dongson-api` và `dongson-web`. Access JWT chấp nhận thuật toán HS256.

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
python -m pip install -r requirements.txt
python scripts/init_database.py
python -m uvicorn asgi:app --host 127.0.0.1 --port 5000 --no-access-log
```

Với database đã có bảng người dùng, thay lệnh khởi tạo bằng `python scripts/init_database.py --auth-only`. Cả hai lệnh đều áp dụng schema tường minh. Ứng dụng không tự chạy migration khi khởi động.

Tại `apps/web`, chạy `python -m http.server 5500` rồi mở [website local](http://localhost:5500). Hai tiến trình cùng hostname `localhost` và khác port, nên local dùng CORS cho đúng origin cụ thể. API nghe cổng 5000. Các request thay đổi trạng thái xác thực phải có header `Origin` được phép. [API docs local](http://localhost:5000/docs)

## Bật đăng nhập Google

1. Trong Google Auth Platform, tạo OAuth client loại **Web application**. Nếu app đang ở chế độ **Testing**, thêm tài khoản Google dùng thử vào **Test users**.
2. Thêm **Authorized redirect URI** bằng `API_PUBLIC_ORIGIN` cộng `/api/v1/auth/google/callback`. Local dùng đúng `http://localhost:5000/api/v1/auth/google/callback`.
3. Thêm `GOOGLE_CLIENT_ID` và `GOOGLE_CLIENT_SECRET` vào môi trường backend rồi khởi động lại.
4. Dùng **Tiếp tục với Google** ở trang Đăng nhập. Nếu email đã thuộc tài khoản Đông Sơn, đăng nhập bằng mật khẩu rồi dùng **Hồ sơ → Liên kết Google**. Gỡ liên kết cần xác nhận mật khẩu, còn phương thức đăng nhập khả dụng và thu hồi các phiên hiện có.

Backend dùng Authorization Code, PKCE S256, state một lần gắn với trình duyệt và nonce khớp ID token. `(provider, subject)` là khóa định danh, nên thay đổi email Google không đổi tài khoản Đông Sơn. Tạo tài khoản Google lần đầu yêu cầu email Google đã xác minh. [Google OpenID Connect](https://developers.google.com/identity/openid-connect/openid-connect?hl=en)

## Đưa lên môi trường công khai

1. Phục vụ web và chuyển tiếp `/api/*` tới Uvicorn qua **cùng một origin HTTPS**. Đặt `APP_ENV=production` và đặt `WEB_ORIGIN`, `API_PUBLIC_ORIGIN` theo origin đó. Giữ danh sách `CORS_ORIGINS` cụ thể. Cấu hình proxy chuyển tiếp HTTPS và chỉ tin forwarded headers từ proxy quản lý được. Không ghi query của callback Google hoặc các header cookie/authorization trong log proxy.
2. Sao lưu schema và dữ liệu theo quy trình của môi trường. Dùng role PostgreSQL sở hữu các bảng để chạy `python scripts/init_database.py --auth-only`. Migration bổ sung các bảng xác thực và đổi bảng định danh Google cũ sang khóa `(provider, subject)` nếu có. Nó giữ ID và quan hệ dữ liệu, bật RLS trên `users` và các bảng auth. Backend dùng role PostgreSQL của nó để truy cập các bảng đó.
3. Phát hành frontend và backend cùng đợt. HTML và JavaScript nên được tái xác thực cache sau đổi phiên bản. Người dùng còn JWT stateless từ bản phát hành cũ cần đăng nhập lại một lần. Từ `apps/api`, chạy `python -m uvicorn asgi:app --host 0.0.0.0 --port 5000 --no-access-log`. Kiểm tra `/health`, login và `/api/v1/game-sessions/me`. Kiểm tra redirect Google nếu đã cấu hình đăng nhập Google.
4. Access JWT có hạn tối đa 10 phút, chỉ nằm trong bộ nhớ của trang và đi qua `Authorization: Bearer`. Refresh cookie giới hạn ở `/api/v1/auth`, có `HttpOnly`, `Secure` và `SameSite=Lax` ở production. Phiên không ghi nhớ dùng session cookie và hết hạn tuyệt đối sau 12 giờ. Phiên ghi nhớ có hạn tối đa 30 ngày; refresh giữ nguyên mốc này. Khi hai request dùng chung refresh token, trong 5 giây request đến sau nhận `409` và không được cấp token. Replay sau khoảng này thu hồi phiên. Browser dùng Web Locks để điều phối các tab và chỉ tự thử lại các API đọc khi JWT hết hạn.

### Quay lui

Ưu tiên quay lui về một bản ứng dụng đọc được **cả bcrypt và Argon2id** và hiểu dữ liệu tài khoản Google, giữ nguyên các bảng và ID đã có. Nếu cần buộc đăng nhập lại trong lúc quay lui, dùng thao tác thu hồi phiên ở PostgreSQL theo phạm vi thay đổi hoặc đổi khóa JWT kèm thu hồi các phiên phát hành trước đó. Bản Flask cũ chỉ đọc bcrypt sẽ không xác thực được mật khẩu mới hoặc hash đã nâng lên Argon2id, và không có luồng đăng nhập cho tài khoản chỉ có Google. Giữ bản xác thực tương thích để bảo toàn khả năng đăng nhập. Bản sao database trước migration chỉ dùng theo quyết định vận hành có đối soát các ghi mới.

### Kiểm thử

Chạy `python -m unittest discover -s tests -v` từ `apps/api`. Đặt `AUTH_TEST_DATABASE_URL` tới PostgreSQL thử nghiệm để bật integration tests. Bộ test tạo schema riêng, đặt dữ liệu bcrypt và điểm trước migration, dùng OIDC giả lập rồi dọn schema.
