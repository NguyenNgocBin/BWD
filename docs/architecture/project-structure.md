# Cấu trúc dự án

```text
apps/
├── web/
│   ├── index.html, pages/       Điểm vào và các URL công khai
│   ├── assets/                  Ảnh, mô hình và video
│   ├── styles/                  CSS base, components và pages
│   └── scripts/                 JavaScript shared và features
└── api/
    ├── asgi.py                  Điểm vào và factory FastAPI
    ├── app.py                   Lệnh chạy Uvicorn với cấu hình API local
    ├── museum_api/
    │   ├── core/                Cấu hình ứng dụng và đường dẫn
    │   ├── modules/
    │   │   ├── auth/            FastAPI, tài khoản, JWT, phiên và Google
    │   │   ├── games/           Danh mục game, lượt chơi và tổng hợp điểm
    │   │   ├── progression/     Thành tựu và nhiệm vụ
    │   │   ├── leaderboard/     Thứ hạng và bộ lọc
    │   │   └── chat/            Chat, phản hồi và truy xuất RAG trong rag/
    │   └── infrastructure/
    │       ├── database/        Kết nối PostgreSQL, bootstrap và schema
    │       └── ai/              Adapter Gemini, hash embedding và cache
    ├── knowledge/               Nguồn Markdown của chatbot
    ├── vector_store/            Dữ liệu Chroma và active manifest
    ├── scripts/                 Khởi tạo database, audit và ingest
    └── tests/                   Bộ kiểm thử backend
evaluation/rag/                  Dataset, lệnh đánh giá và báo cáo
docs/                            Kiến trúc, quy ước, vận hành và báo cáo dự án
```

## Đặt một chức năng mới ở đâu

Đặt điểm nhận HTTP của chức năng trong `routes.py` của module, xử lý request/response ở `controller.py`, nghiệp vụ ở `service.py` và SQL ở repository cùng module. Ví dụ, API liên quan đến thành tựu thuộc `modules/progression/`. Trang hoặc thành phần tương ứng đặt JavaScript trong `apps/web/scripts/features/` và CSS trong `apps/web/styles/pages/` hoặc `styles/components/` nếu dùng lại trên nhiều trang.

Luồng phụ thuộc là `route → controller → service → repository → PostgreSQL`. Controller chịu trách nhiệm cho hợp đồng HTTP. Service có thể gọi nghiệp vụ của module khác trong luồng đang có. Repository gọi lớp kết nối trong `infrastructure/database`. Các adapter embedding và sinh câu trả lời nằm trong `infrastructure/ai`, còn chính sách truy xuất và định dạng nguồn thuộc `modules/chat/rag`. [Chi tiết kiến trúc backend](backend-architecture.md)

## Kho tri thức và các đường dẫn có ý nghĩa với dữ liệu

- Sửa tài liệu nguồn trong `apps/api/knowledge/`. Thư mục vật lý được xác định trong `museum_api/core/paths.py`, còn ID nguồn như `knowledge/artifacts/ngoc_lu.md` được giữ ổn định cho Chroma và dataset đánh giá.
- Giữ dữ liệu sinh ra trong `apps/api/vector_store/`. Build V3 active, các build trước đó và store V2/legacy được di chuyển nguyên trạng. Metadata `repo:` trong tài liệu Markdown và đường dẫn báo cáo trong các manifest đã sinh là tham chiếu lịch sử. Chúng được giữ cùng nội dung gốc để bảo toàn checksum và fingerprint. `knowledge_pipeline.py` đọc `references` như metadata. `retrieval.py` chỉ chọn URL HTTP(S) cho trường link ngoài của thẻ nguồn. Các tham chiếu `repo:` vì vậy không được mở dưới dạng đường dẫn runtime.
- Dataset và báo cáo nằm trong `evaluation/rag/`. Các script khởi tạo, audit và ingest nằm trong `apps/api/scripts/`. [Hướng dẫn đánh giá](../../evaluation/rag/README.md) · [Quy tắc quản lý vector store](../../apps/api/vector_store/README.md)
- Giữ URL trang và anchor nguồn chatbot khi di chuyển tệp. Chuỗi như `../images/TrongDong.png` đã có trong dữ liệu avatar là giá trị lưu qua API. Giao diện phân giải chúng sang tài nguyên mới khi hiển thị, rồi dùng giá trị gốc nếu người dùng lưu lại avatar.

Xem [quy tắc đặt tên](../standards/naming-conventions.md) để biết ví dụ về tên tệp mới và tên gắn với hợp đồng hiện tại.
