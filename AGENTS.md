# Hướng dẫn làm việc trong repository

- Đọc [cấu trúc dự án](docs/architecture/project-structure.md) và [quy tắc đặt tên](docs/standards/naming-conventions.md) trước khi đổi đường dẫn hoặc thêm module.
- Mã giao diện nằm ở `apps/web`. Đặt các router FastAPI theo chức năng trong `apps/api/museum_api/modules`. Xem [kiến trúc backend](docs/architecture/backend-architecture.md) khi sửa một luồng API.
- Dùng lệnh kiểm thử trong [README](README.md). Để kiểm tra RAG offline, dùng `--validate-only` và `--check`. Build đang phục vụ được xác định bởi `apps/api/vector_store/chroma_v3/active.json`.
