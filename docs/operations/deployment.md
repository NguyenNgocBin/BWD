# Đường dẫn triển khai

| Thành phần | Thư mục gốc | Điểm vào |
|---|---|---|
| Web tĩnh | `apps/web` | `index.html` |
| Backend Vercel | `apps/api` | `app.py` và biến WSGI `app` |
| GitHub Actions | Repository, với working directory `apps/api` | `.github/workflows/backend-quality.yml` |

Đặt web root hoặc thư mục xuất bản là `apps/web`. Website tiếp tục dùng `/pages/Map.html` với chữ `M` hoa. Ảnh, mô hình và video được phục vụ từ `/assets/`. Quiz sử dụng mô hình MediaPipe qua CDN nếu chưa có `assets/models/face_landmarker.task` cục bộ.

Trong dự án backend trên Vercel, đặt **Root Directory** thành `apps/api` cho lần triển khai tiếp theo. `apps/api/vercel.json` vẫn chuyển request tới Flask và dùng `app.py` trong root mới. Kho `knowledge/` và `vector_store/` nằm bên dưới root đó. Khi kiểm tra bản đóng gói, xác nhận schema SQL, Markdown và toàn bộ build mà active manifest trỏ tới có trong bundle. [Cấu hình Root Directory trên Vercel](https://vercel.com/docs/builds/configure-a-build)

Frontend dùng backend local ở `http://localhost:5000` theo cấu hình hiện tại. Khi triển khai web công khai, các URL API của frontend cần dùng origin backend của môi trường đó. Cấu hình `CORS_ORIGINS` của Flask theo origin frontend. Xem [README](../../README.md) để chạy local và kiểm tra offline.
