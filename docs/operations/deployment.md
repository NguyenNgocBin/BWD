# Đường dẫn triển khai

| Thành phần | Thư mục gốc | Điểm vào |
|---|---|---|
| Web tĩnh | `apps/web` | `index.html` |
| Backend Flask | `apps/api` | `app.py` và biến WSGI `app` |
| GitHub Actions | Repository, với working directory `apps/api` | `.github/workflows/backend-quality.yml` |

Đặt web root hoặc thư mục xuất bản là `apps/web`. Website tiếp tục dùng `/pages/Map.html` với chữ `M` hoa. Ảnh, mô hình và video được phục vụ từ `/assets/`. Quiz sử dụng mô hình MediaPipe qua CDN nếu chưa có `assets/models/face_landmarker.task` cục bộ.

Chạy backend từ `apps/api`. Điểm vào WSGI là `app:app`. Khi đóng gói, giữ schema SQL, kho `knowledge/` và thư mục `vector_store/`, gồm build được chọn trong `vector_store/chroma_v3/active.json`.

Frontend dùng backend local ở `http://localhost:5000` theo cấu hình hiện tại. Khi triển khai web công khai, các URL API của frontend cần dùng origin backend của môi trường đó. Cấu hình `CORS_ORIGINS` của Flask theo origin frontend. Xem [README](../../README.md) để chạy local và kiểm tra offline.
