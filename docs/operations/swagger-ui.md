# Mở Swagger UI của Đông Sơn

Swagger UI chạy cùng backend FastAPI ở cổng `5000`. [Mở Swagger UI](http://localhost:5000/docs)

- [Kiểm tra backend](http://localhost:5000/health)
- [Xem đặc tả OpenAPI dạng JSON](http://localhost:5000/openapi.json)

## Thử một endpoint

1. Mở `GET /health` trong Swagger UI.
2. Bấm **Try it out**, rồi bấm **Execute**.
3. Khi backend đang chạy, yêu cầu trả về mã `200` và nội dung `{"status":"ok"}`.

## Chạy lại backend để thử đăng ký hoặc đăng nhập

Các API xác thực dùng `POST` hoặc `PUT` kiểm tra địa chỉ gửi yêu cầu. Nếu Swagger UI trả `403 ORIGIN_NOT_ALLOWED`, hãy dừng backend đang chạy rồi chạy các lệnh dưới đây từ thư mục gốc của dự án. Cấu hình này áp dụng cho phiên chạy local, với frontend ở cổng `5501`.

```powershell
cd apps/api
$env:WEB_ORIGIN = 'http://localhost:5501'
$env:CORS_ORIGINS = 'http://localhost:5501,http://localhost:5000'
.\.venv\Scripts\python.exe -m uvicorn asgi:app --host 127.0.0.1 --port 5000 --no-access-log
```

Trong Swagger UI, mở `POST /api/v1/auth/register` để thử tạo tài khoản hoặc `POST /api/v1/auth/login` để thử đăng nhập. [Hợp đồng API](../architecture/api-contract.md)
