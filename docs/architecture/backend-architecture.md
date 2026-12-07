# Kiến trúc backend

Các nhóm auth, chat, game, tiến độ và bảng xếp hạng khai báo `APIRouter` trong `apps/api/museum_api/modules/` và chạy trong cùng ứng dụng FastAPI. [Hợp đồng API](api-contract.md)

## Luồng phụ thuộc chính

```text
HTTP request
  -> routes.py          khai báo URL, method và dependency
  -> controller.py     đọc request, gọi use case, tạo HTTP response
  -> service.py        validation và nghiệp vụ
  -> repository.py    truy vấn PostgreSQL
  -> infrastructure/database/connection.py     connection pool
```

Các tệp trong sơ đồ nằm trong từng module nghiệp vụ. Đường dẫn đến file Python và SQL bên dưới tương đối với `apps/api/museum_api/`.

- Route không chứa nghiệp vụ hoặc SQL.
- Controller không gọi repository trực tiếp.
- Service nhận dữ liệu Python từ controller và giữ quy tắc nghiệp vụ.
- Repository không quyết định thông báo hoặc status HTTP.
- Cấu hình môi trường của ứng dụng nằm ở `core/settings.py`; kết nối database nằm riêng ở `infrastructure/database/connection.py`.

## Khởi động ứng dụng và database

Điểm vào HTTP là `asgi:app`. Factory `create_asgi_app()` đăng ký router, CORS và cấu hình auth. Khởi tạo pool PostgreSQL diễn ra ở lần truy cập database đầu tiên. Các handler và dependency gọi PostgreSQL hoặc RAG đồng bộ chạy trong thread pool. Repository trả kết nối về pool sau commit hoặc rollback.

Chạy các lệnh sau từ `apps/api` để áp dụng schema và khởi động API.

```bash
python scripts/init_database.py
python -m uvicorn asgi:app --host 127.0.0.1 --port 5000 --no-access-log
```

`infrastructure/database/schema.sql` là schema cơ sở kèm seed. `auth_schema.sql` bổ sung bảng phiên, định danh Google, giao dịch OAuth, mã một lần và giới hạn đăng nhập. Chạy `python scripts/init_database.py --auth-only` để cập nhật riêng phần auth trên database hiện có. [Vận hành JWT và Google](../operations/deployment.md).

## Ranh giới RAG

| Module | Trách nhiệm |
|---|---|
| `modules/chat/service.py` | Điều phối một lượt chat, history, fallback, log và response metadata |
| `modules/chat/rag/retrieval.py` | Facade chọn version; tạo context cho LLM và source card công khai |
| `modules/chat/rag/retrieval_v3.py` | Truy xuất collection V3 active theo manifest và metadata filter |
| `modules/chat/rag/retrieval_v2.py` | Collection semantic V2 để rollback |
| `modules/chat/rag/legacy_retrieval.py` | Collection hash cũ, chỉ để rollback khẩn cấp |
| `modules/chat/rag/hybrid_retrieval.py` | BM25, reciprocal-rank fusion và heuristic reranker dùng chung |
| `infrastructure/ai/gemini_embeddings.py` | Gemini embedding; query runtime fail-fast, ingest có policy riêng |
| `modules/chat/rag/knowledge_pipeline.py` | Đọc metadata, audit và semantic chunking |
| `modules/chat/rag/collection_manifest.py` | Build bất biến, active manifest, checksum và kiểm tra đồng bộ |

V3 không được import hàm private của V2. Câu hỏi runtime chỉ dùng key embedding đầu tiên, một lần gọi và timeout ngắn; không sleep hoặc thử lần lượt nhiều key trong request người dùng. Retry ingest là opt-in qua biến môi trường vì pipeline đã có cache/checkpoint.

## Dữ liệu sinh tự động

- `knowledge/**/*.md` là nguồn nội dung gốc cần review và version control.
- `vector_store/chroma_v3/active.json` chỉ tới build V3 đang phục vụ.
- `vector_store/chroma_v3/builds/<fingerprint>/` là output bất biến của ingest.
- `vector_store/chroma_v2/` và `vector_store/chroma/` chỉ giữ cho rollback; không trộn vector giữa các version.
- `embedding_cache.sqlite3*`, log và response thử nghiệm là runtime artifact, không phải mã nguồn.

Không xóa build mà `active.json` đang trỏ tới. Trước khi dọn build cũ, luôn chạy:

```bash
python scripts/ingest_knowledge_v3.py --check
```

## Lệnh kiểm tra chuẩn

Chạy từ `apps/api`. Các kiểm tra dưới đây chạy offline.

```bash
python -m unittest discover -s tests -v
python -m compileall -q asgi.py app.py museum_api scripts tests ../../evaluation/rag
python scripts/ingest_knowledge_v3.py --validate-only
python ../../evaluation/rag/run_rag_eval.py --validate-only
python scripts/ingest_knowledge_v3.py --check
```

Chỉ chạy ingest/evaluation semantic khi chủ động muốn dùng quota provider.

## Nợ kỹ thuật còn lại

- `modules/chat/rag/knowledge_pipeline.py` và `modules/chat/rag/collection_manifest.py` vẫn lớn; chỉ nên tách tiếp sau khi bổ sung characterization test cho từng chức năng.
- `modules/leaderboard/repository.py` còn nhiều SQL gần giống nhau.
- CI offline đã chạy test, compile, validate knowledge/dataset và benchmark chunking; semantic/LLM evaluation, integration PostgreSQL và kiểm tra deploy vẫn chưa tự động.
- Các controller ngoài chat chưa dùng chung một error envelope và structured logging.
