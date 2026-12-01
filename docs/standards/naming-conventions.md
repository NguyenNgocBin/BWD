# Quy tắc đặt tên

| Đối tượng | Quy tắc | Ví dụ nên dùng | Ví dụ nên tránh |
|---|---|---|---|
| Package, module, hàm và biến Python | `snake_case` theo trách nhiệm | `collection_manifest.py`, `get_current_user` | `handle.py`, `getCurrentUser` |
| Class và exception Python | `PascalCase` | `GameSessionError` | `game_session_error` |
| Hằng số Python và JavaScript | `UPPER_SNAKE_CASE` | `VECTOR_STORE_DIR` | `vectorStoreDir` cho hằng cấu hình |
| Tệp kiểm thử Python | `test_<subject>.py` | `test_backend_boundaries.py` | `test_stuff.py` |
| Tệp HTML, CSS, JavaScript mới | `kebab-case` | `true-false-quiz.js`, `learning-path.css` | `trueFalseQuiz.js`, `Learning_Path.css` |
| Hàm và biến JavaScript | `camelCase` | `resolveAvatarAsset` | `resolve_avatar_asset` |
| Class JavaScript | `PascalCase` | `DrumModelViewer` | `drum_model_viewer` |
| Tài liệu và thư mục mới | Thư mục viết thường và mô tả chức năng. Tài liệu dùng `kebab-case` | `architecture/project-structure.md` | `misc/new-notes.md` |

Trong module nghiệp vụ, dùng `routes.py`, `controller.py`, `service.py` và `repository.py` khi tên module đã đủ ngữ cảnh. Khi có nhiều repository, dùng tên theo dữ liệu được truy cập, ví dụ `catalog_repository.py` và `session_repository.py`. Giữ các tên chuẩn như `README.md` và `AGENTS.md`.

Các URL HTML công khai, CSS selector, ID nguồn RAG và game code hiện có là tên được tham chiếu ở nơi khác. Ví dụ, `Map.html` và `codechayquiz.html` giữ nguyên cách viết để các URL đang được sử dụng tiếp tục mở được. Nội dung hiển thị dùng tiếng Việt.
