# Hợp đồng HTTP của Đông Sơn

Đối chiếu với `app.url_map` của bản Flask tại `8b2f561` và bản ASGI hỗn hợp trước khi chuyển. Bản Flask có 13 endpoint nghiệp vụ và 2 endpoint vận hành. Bản hỗn hợp đã chuyển 6 endpoint auth sang FastAPI và thêm 13 endpoint auth khác. Sau khi chuyển 7 endpoint nghiệp vụ còn lại, toàn bộ 26 endpoint nghiệp vụ chạy trên FastAPI.

## Chat, game, tiến độ và bảng xếp hạng

Frontend gọi các URL dưới đây với prefix `/api/v1`. Các lỗi nghiệp vụ game và bảng xếp hạng dùng `{message}`. Lỗi xác thực dùng `{message, code}`, status `401` và header `WWW-Authenticate: Bearer`. Lỗi chat dùng `{message, error_code, request_id}`.

| Method và URL | Đầu vào | Xác thực | Status và dữ liệu caller dùng | Kiểm chứng |
|---|---|---|---|---|
| `POST /chat/ask` | JSON `question`, `history`, `top_k` và header `X-Request-ID` tùy chọn | Công khai | `200` với `answer`, `sources`, gợi ý và `interaction_id`. Lỗi `400/500/503` | Chatbox; test chat và hợp đồng HTTP |
| `POST /chat/feedback` | JSON `interaction_id`, `helpful`, `reason` tùy chọn | Công khai | `200` với `message`, `interaction_id`, `helpful`. Lỗi `400/404/500/503` | Test phản hồi và hợp đồng HTTP |
| `GET /chat/status` | Header `X-Request-ID` tùy chọn | Công khai | `200/503` theo `ready`; metadata build và request ID. Lỗi đọc trạng thái `500` | HTTP và test hợp đồng |
| `POST /game-sessions/` | JSON `game_code`, điểm, số câu, thời gian, chuỗi đúng, level, metadata | Bearer | `201` với `session`, `game_stats`, `user_total_score`, `leaderboard`, `progression`. Lỗi `400/401/500` | PostgreSQL, test hợp đồng và trò Lật thẻ |
| `GET /game-sessions/me` | Query `limit` tùy chọn | Bearer | `200` với `sessions`. Lỗi `400/401/500` | PostgreSQL và hồ sơ |
| `GET /progression/me` | Không có body | Bearer | `200` với `achievements`, `daily_missions`, số nhiệm vụ. Lỗi `401/500` | PostgreSQL và hồ sơ |
| `GET /leaderboard/` | Query `scope`, `limit`, `period`, `group` tùy chọn | Bearer tùy chọn | `200` với `entries`, `current_user` và bộ lọc. Lỗi `400/401/500` | PostgreSQL và bảng xếp hạng |
| `GET /` | Không có body | Công khai | `200`, HTML `Server dang chay` | Test hợp đồng |
| `GET /health` | Không có body | Công khai | `200`, `{"status":"ok"}` | HTTP và test factory |

`POST /api/v1/game-sessions` và `GET /api/v1/leaderboard` chuyển hướng `308` tới URL có dấu `/` và giữ query. Các endpoint vận hành và nghiệp vụ chuyển từ Flask vẫn hỗ trợ `HEAD` ở URL đọc và `OPTIONS`. CORS preflight cho frontend dùng cùng chính sách origin với auth. Avatar là chuỗi lưu qua API hồ sơ. Frontend chuyển `../images/TrongDong.png` sang tài nguyên tĩnh `../assets/images/TrongDong.png` khi hiển thị. Route `/static/<path>` trước đây do Flask tự sinh, với thư mục tĩnh API không tồn tại. Assets được phục vụ từ `apps/web`.

## Auth

Các URL trong bảng có prefix `/api/v1/auth`. `POST` và `PUT` yêu cầu `Origin` hợp lệ. Lỗi auth dùng `{message, code}`. JSON ngoài schema trả `422`. Các thao tác bị giới hạn theo tần suất có thể trả `429`.

| Method và URL | Đầu vào | Xác thực | Status và dữ liệu caller dùng |
|---|---|---|---|
| `GET /options` | Không có body | Công khai | `200`, `google_enabled` |
| `POST /register` | `username`, `email`, `password` | Công khai | `201`, `user`, `message`; lỗi `400/409/503` |
| `POST /login` | `email`, `password`, `remember` | Công khai | `200`, `user`, `access_token`, `token_type`, `expires_in`, cookie refresh; lỗi `401/403` |
| `POST /refresh` | Cookie refresh | Phiên | `200`, payload phiên và cookie mới; lỗi `401/409` |
| `GET /me` | Không có body | Bearer | `200`, `user`; lỗi `401` |
| `POST /logout` | Cookie refresh hoặc Bearer | Tùy chọn | `200`, `message`, xóa cookie |
| `POST /logout-all` | Không có body | Bearer | `200`, `message`, xóa cookie; lỗi `401` |
| `PUT /profile` | `username`, `email`, `avatar`, `class_group`, `current_password` | Bearer | `200`, `user`, `message`; lỗi `400/401/403/409/503` |
| `PUT /change-password` | `current_password`, `new_password` | Bearer | `200`, `message`, xóa cookie; lỗi `400/401/409` |
| `POST /email/resend` | `email` | Công khai | `200`, `message` |
| `POST /email/verify` | `code` | Mã một lần | `200`, `message`; lỗi `400` |
| `POST /password/forgot` | `email` | Công khai | `200`, `message` |
| `POST /password/reset` | `code`, `new_password` | Mã một lần | `200`, `message`; lỗi `400` |
| `POST /password/setup/start` | Không có body | Bearer | `200`, `message`; lỗi `401/403/503` |
| `POST /password/setup` | `code`, `new_password` | Bearer và mã một lần | `200`, `message`, xóa cookie; lỗi `400/401` |
| `POST /google/start` | `remember` | Công khai | `200`, `authorization_url`, cookie OAuth; lỗi `502/503` |
| `POST /google/link` | `password` | Bearer | `200`, `authorization_url`, cookie OAuth; lỗi `401/403/502/503` |
| `POST /google/unlink` | `password` | Bearer | `200`, `message`, xóa cookie; lỗi `401/403/409` |
| `GET /google/callback` | Query `code`, `state` hoặc lỗi Google, cookie OAuth | Giao dịch OAuth | `303` về frontend và cập nhật cookie tùy kết quả |

Kiểm thử auth dùng PostgreSQL thử nghiệm và nhà cung cấp Google/email giả lập. JWT có phiên do bản ASGI hỗn hợp phát hành dùng lại được với cùng khóa, issuer, audience và bản ghi phiên còn hiệu lực. JWT Flask stateless chỉ có `user_id` và `exp` đã bị bản hỗn hợp từ chối, nên người dùng còn token loại đó đăng nhập lại bằng tài khoản hiện có.

`/docs`, `/docs/oauth2-redirect`, `/redoc` và `/openapi.json` là endpoint tài liệu của FastAPI.
