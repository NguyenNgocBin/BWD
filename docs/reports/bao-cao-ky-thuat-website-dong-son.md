# Báo cáo kỹ thuật website Đông Sơn Digital Museum

- **Ngày rà soát** · 14/12/2026
- **Phiên bản đối chiếu** · Nhánh `develop`, commit `02b03f4`
- **Phạm vi** · Website, FastAPI, PostgreSQL, hệ thống tài khoản, trò chơi, bảng xếp hạng và chatbox RAG V3.

Tài liệu này dùng góc nhìn của một người mới tiếp nhận dự án. Đọc từ đầu để hiểu cách các thành phần nối với nhau. Khi cần tìm chỗ sửa một chức năng, dùng [bảng tra cứu mã nguồn](#11-tra-cứu-mã-nguồn).

## Mục lục

1. [Tổng quan hệ thống](#1-tổng-quan-hệ-thống)
2. [Công nghệ và tổ chức mã](#2-công-nghệ-và-tổ-chức-mã)
3. [Giao diện và các trang](#3-giao-diện-và-các-trang)
4. [Tài khoản và phiên đăng nhập](#4-tài-khoản-và-phiên-đăng-nhập)
5. [Trò chơi và lưu điểm](#5-trò-chơi-và-lưu-điểm)
6. [Hồ sơ, bảng xếp hạng và thành tựu](#6-hồ-sơ-bảng-xếp-hạng-và-thành-tựu)
7. [Chatbox AI Đông Sơn và RAG](#7-chatbox-ai-đông-sơn-và-rag)
8. [Dữ liệu nằm ở đâu](#8-dữ-liệu-nằm-ở-đâu)
9. [Chạy và vận hành dự án](#9-chạy-và-vận-hành-dự-án)
10. [Kết quả kiểm thử và giới hạn hiện tại](#10-kết-quả-kiểm-thử-và-giới-hạn-hiện-tại)
11. [Tra cứu mã nguồn](#11-tra-cứu-mã-nguồn)

## 1. Tổng quan hệ thống

Đông Sơn Digital Museum là website bảo tàng số về văn hóa Đông Sơn. Khách có thể đọc bài học, mở hồ sơ hiện vật, xem mô hình trống đồng 3D, khám phá địa điểm trên bản đồ, chơi trò chơi và hỏi AI Đông Sơn. Tài khoản cho phép đồng bộ điểm, lịch sử chơi, thứ hạng và huy hiệu với máy chủ.

Một hành trình điển hình bắt đầu ở **Học vui**, tiếp tục qua **Lộ trình** hoặc **Tài liệu**, rồi đến **Triển lãm** và **Trò chơi**. Nếu người dùng muốn biết thêm về một hiện vật, họ có thể hỏi chatbox ngay trên trang đang mở. Thẻ nguồn trong câu trả lời có thể đưa họ trở lại hồ sơ hiện vật hoặc một trang hướng dẫn liên quan.

```mermaid
flowchart LR
    User["Người dùng"] --> Browser["Trình duyệt"]
    Static["Máy chủ web tĩnh<br/>HTML, CSS, JS, ảnh, GLB, video"] --> Browser
    Browser -->|"HTTP và JSON /api/v1"| API["FastAPI trên Uvicorn"]
    API -->|"Tài khoản, lượt chơi, điểm, feedback"| PG[("PostgreSQL")]
    API -->|"Đoạn tri thức và vector"| Chroma[("ChromaDB")]
    API -->|"Embedding câu hỏi và sinh câu trả lời"| Gemini["Google Gemini API"]
    Browser -->|"Bản đồ nền, thư viện trình duyệt, tour nhúng"| External["Nguồn tài nguyên ngoài"]
    Browser -->|"Đăng nhập Google khi người dùng chọn"| Google["Google OAuth / OpenID Connect"]
    API -->|"Đổi mã và xác minh danh tính"| Google
```

Khi mở một trang, trình duyệt lấy HTML, CSS và JavaScript từ web tĩnh. JavaScript gọi API khi cần dữ liệu người dùng hoặc kết quả xử lý phía máy chủ. Ví dụ, nội dung giới thiệu trên trang chủ nằm sẵn trong HTML, còn lịch sử chơi trong hồ sơ được lấy từ PostgreSQL qua FastAPI. Trò ghép hình và bộ xem 3D xử lý thao tác tương tác ngay trên trình duyệt.

**Hai kho dữ liệu có vai trò khác nhau.** PostgreSQL giữ bản ghi nghiệp vụ như tài khoản, phiên, các ván đã lưu và phản hồi chat. ChromaDB giữ chỉ mục phục vụ tìm đoạn tài liệu cho RAG. Nguồn nội dung để tạo lại chỉ mục là các file Markdown trong `apps/api/knowledge/`. [Cấu trúc dự án](../architecture/project-structure.md)

## 2. Công nghệ và tổ chức mã

### Công nghệ được sử dụng

| Công nghệ | Vai trò trong dự án |
|---|---|
| **HTML, CSS, JavaScript thuần** | Frontend nhiều trang. Mỗi trang có URL HTML riêng. CSS chia thành kiểu chung, kiểu theo trang và thành phần dùng lại. JavaScript cập nhật DOM, xử lý biểu mẫu, thao tác game và gọi API bằng `fetch`. |
| **Python, FastAPI, Pydantic, Uvicorn** | Uvicorn phục vụ ứng dụng ASGI. FastAPI đăng ký route, dependency, CORS và OpenAPI. Pydantic hỗ trợ mô hình dữ liệu đầu vào. FastAPI cũng cung cấp Swagger UI. |
| **PostgreSQL, psycopg2** | PostgreSQL lưu dữ liệu quan hệ. Backend dùng pool kết nối và SQL trong repository. Cấu hình local kết nối qua `DATABASE_URL`. Dự án có hướng dẫn dùng Supabase làm nơi chạy PostgreSQL. |
| **Argon2id, bcrypt, PyJWT** | Băm mật khẩu mới, tiếp tục đọc hash bcrypt cũ và ký/xác minh access token JWT. Phiên đăng nhập có bản ghi trong PostgreSQL. |
| **Authlib, joserfc, httpx2** | Thực hiện tích hợp Google OAuth/OIDC, trao đổi mã và xác minh token nhận từ Google. |
| **ChromaDB, Gemini, PyYAML** | Parse metadata YAML của kho tri thức, lưu và tìm vector trong Chroma, gọi Gemini để tạo embedding và sinh câu trả lời. |
| **Three.js 0.160.0, WebGL, GLTFLoader, OrbitControls** | Kết xuất mô hình GLB, tải dữ liệu 3D, xoay và thu phóng hiện vật trong trình duyệt. |
| **Leaflet 1.9.4, OpenStreetMap** | Tạo bản đồ, đặt marker và popup trên các ô bản đồ nền. Hồ sơ hiện vật có thêm bản đồ nhúng theo tọa độ. |
| **MediaPipe Tasks Vision 0.10.14, webcam** | Tìm điểm mốc khuôn mặt trên khung hình video và suy ra hướng nghiêng đầu để chọn đáp án trong quiz. |
| **GitHub Actions, unittest** | Chạy các kiểm tra backend offline, biên dịch Python và kiểm tra dữ liệu RAG trong CI. |

Các phiên bản thư viện phía trình duyệt ở trên lấy từ URL import trong mã. [Thư viện backend](../../apps/api/requirements.txt) · [Import Three.js](../../apps/web/pages/trienlam.html) · [Import Leaflet](../../apps/web/pages/Map.html) · [Import MediaPipe](../../apps/web/scripts/features/games/true-false-quiz.js)

### Cấu trúc repository

```text
apps/
├── web/
│   ├── index.html, pages/        Trang chủ và các URL HTML
│   ├── styles/                  CSS chung, theo trang và theo thành phần
│   ├── scripts/shared/          Phiên đăng nhập, chatbox, hiệu ứng cuộn
│   ├── scripts/features/        Xử lý từng trang và từng trò chơi
│   └── assets/                  Ảnh, video và mô hình GLB
└── api/
    ├── asgi.py                  Tạo ứng dụng FastAPI, khai báo router và middleware
    ├── app.py                   Điểm chạy Uvicorn theo cấu hình local
    ├── museum_api/
    │   ├── core/                Cấu hình, đường dẫn và tiện ích HTTP
    │   ├── modules/             auth, games, progression, leaderboard, chat
    │   └── infrastructure/      Kết nối PostgreSQL và adapter Gemini
    ├── knowledge/               Markdown nguồn của chatbot
    ├── vector_store/            Chỉ mục Chroma, manifest, cache embedding
    ├── scripts/                 Khởi tạo schema, audit và ingest tri thức
    └── tests/                   Kiểm thử backend
evaluation/rag/                  Bộ câu hỏi chuẩn, trình đánh giá và benchmark
docs/                            Kiến trúc, vận hành và báo cáo
```

Một luồng backend thường đi theo **router → controller → service → repository**. Router khai báo URL và điều kiện xác thực. Controller nhận dữ liệu HTTP, gọi nghiệp vụ và chuyển kết quả thành response. Service kiểm tra dữ liệu, áp dụng quy tắc nghiệp vụ và phối hợp các thành phần. Repository chạy SQL và chuyển dữ liệu từ cơ sở dữ liệu về dạng Python. Với chatbox, service gọi bộ truy xuất và adapter Gemini, sau đó gọi repository PostgreSQL để ghi nhận tương tác.

Ví dụ với `POST /api/v1/game-sessions/`, dependency xác thực lấy người chơi từ JWT và bản ghi phiên. Controller chuyển JSON sang service trò chơi. Service kiểm tra mã game, điểm và các số liệu. Repository ghi ván chơi và cập nhật thống kê, sau đó service bổ sung kết quả thứ hạng và thành tựu trước khi trả dữ liệu cho trình duyệt. [Kiến trúc backend](../architecture/backend-architecture.md) · [Hợp đồng API](../architecture/api-contract.md) · [Điểm vào FastAPI](../../apps/api/asgi.py)

## 3. Giao diện và các trang

### Bản đồ 15 trang

Các URL trong bảng có gốc từ [thư mục frontend](../../apps/web/).

| Trang | URL | Thành phần và nguồn dữ liệu |
|---|---|---|
| **Trang chủ** | `/` hoặc `/index.html` | Video nền, giới thiệu, hiện vật tiêu biểu, lối vào học và game. JavaScript điều khiển thanh tiến độ cuộn. Khối xếp hạng tuần ở đây dùng nội dung mẫu trong HTML. |
| **Học vui** | `/pages/hocvui.html` | Bài đọc nhập môn về trống đồng, họa tiết và bối cảnh, có lối vào lộ trình. |
| **Lộ trình học** | `/pages/lo-trinh.html` | Năm bài, điều hướng giữa các bài và thanh tiến độ. Bài 1–4 đánh dấu trong trình duyệt. Bài 5 xác nhận qua lịch sử quiz đã đồng bộ. |
| **Tài liệu** | `/pages/tailieu.html` | Tra cứu kiến thức, cấu tạo, phân loại, hoa văn và các hồ sơ hiện vật. Các liên kết nội bộ đưa đến từng mục. |
| **Hồ sơ hiện vật** | `/pages/hien-vat.html?id=ngoc-lu` | Cùng một mẫu trang hiển thị Ngọc Lũ, Hoàng Hạ, Cổ Loa hoặc Tân Long theo `id`. Dữ liệu tóm tắt và tọa độ nằm trong JavaScript. |
| **Triển lãm** | `/pages/trienlam.html` | Thư viện ba mô hình GLB tương tác và một tour triển lãm ảo nhúng từ bên ngoài. |
| **Bản đồ** | `/pages/Map.html` | Nơi phát hiện trống, bảo tàng và các marker địa lý. Có popup, danh sách chọn nhanh và chế độ nhìn toàn cảnh. |
| **Trò chơi** | `/pages/trochoi.html` | Giới thiệu luật chơi và dẫn vào ba game. |
| **Lật thẻ họa tiết** | `/pages/game/motif-hunt.html` | Lật và ghép sáu cặp họa tiết, tính thời gian, điểm và combo. |
| **Ghép hình** | `/pages/game/puzzle.html` | Kéo thả mảnh để ghép trống đồng qua ba cấp. |
| **Đúng/Sai** | `/pages/game/codechayquiz.html` | Quiz kiến thức 25 câu, chia năm chương. Camera dùng để khởi tạo và nhận diện, sau đó có thể chọn bằng nút đáp án. |
| **Xếp hạng** | `/pages/bxh.html` | Đọc dữ liệu thật từ API. Có các bộ lọc theo game, thời gian và lớp/nhóm. |
| **Hồ sơ cá nhân** | `/pages/profile.html` | Yêu cầu phiên hợp lệ. Hiện tài khoản, điểm, lịch sử, nhiệm vụ, huy hiệu và các thao tác quản lý tài khoản. |
| **Đăng ký** | `/pages/register.html` | Kiểm tra tên, email, mật khẩu và xác nhận mật khẩu. Sau khi đăng ký thành công, chuyển tới đăng nhập. |
| **Đăng nhập** | `/pages/login.html` | Đăng nhập email/mật khẩu, tùy chọn ghi nhớ và nút Google nếu backend đã cấu hình. |

Chatbox xuất hiện trên cả 15 trang nhờ `chatbox-ui.js` và CSS dùng chung. `auth-ui.js` là nơi dùng chung cho xác định địa chỉ API, khôi phục phiên, gửi request có Bearer token và cập nhật nút tài khoản trên thanh điều hướng. Hiệu ứng xuất hiện khi cuộn dùng `IntersectionObserver`. Thanh tiến độ cuộn trên trang chủ cập nhật qua `requestAnimationFrame`. [Chatbox dùng chung](../../apps/web/scripts/shared/chatbox-ui.js) · [Xác thực phía trình duyệt](../../apps/web/scripts/shared/auth-ui.js) · [Hiệu ứng cuộn](../../apps/web/scripts/shared/scroll-reveal.js)

### Lộ trình, hiện vật và bản đồ

Bốn bài đầu lần lượt giới thiệu khái niệm trống đồng, hoa văn, kỹ thuật đúc và hiện vật tiêu biểu. Khi bấm **Đánh dấu hoàn thành**, JavaScript lưu danh sách bài đã hoàn thành vào `localStorage` của trình duyệt và vẽ lại thanh tiến độ. Bài 5 đối chiếu tối đa 50 ván gần nhất qua API lịch sử và đánh dấu khi tìm thấy một lượt `codechayquiz`. Danh sách bài đã đánh dấu gắn với bộ nhớ của trình duyệt hiện tại.

Trang hồ sơ hiện vật đọc tham số `id`, chọn mục dữ liệu tương ứng rồi điền nội dung vào cùng một HTML. Hồ sơ có bản đồ nhúng OpenStreetMap và liên kết sang bản đồ lớn kèm tọa độ. Trên trang Bản đồ, `map.js` định nghĩa danh sách địa điểm, dùng Leaflet đặt các marker và liên kết chúng với danh sách chọn nhanh. Chọn một mục thì bản đồ di chuyển tới tọa độ của mục đó và mở thông tin chi tiết. [Lộ trình học](../../apps/web/scripts/features/learning-path.js) · [Dữ liệu hiện vật](../../apps/web/scripts/features/artifact-detail.js) · [Mã bản đồ](../../apps/web/scripts/features/map.js)

### Triển lãm 3D

Khi chọn một hiện vật trong thư viện, JavaScript dùng `GLTFLoader` tải file `.glb` trong `assets/models/`, đưa mô hình vào scene và điều chỉnh camera theo kích thước mô hình. `OrbitControls` xử lý kéo để xoay và cuộn để phóng to. Bộ xem có nút tự xoay, đặt lại góc nhìn và xem toàn màn hình. Trang có phần ảnh tĩnh dự phòng khi điều kiện thiết bị hoặc WebGL không phù hợp. Tour ảo là một `iframe` trỏ đến dịch vụ bên ngoài, độc lập với ba mô hình GLB do website phục vụ. [Trang triển lãm](../../apps/web/pages/trienlam.html) · [Mã bộ xem 3D](../../apps/web/scripts/features/museum-3d.js)

## 4. Tài khoản và phiên đăng nhập

### Đăng ký và đăng nhập bằng mật khẩu

1. `register.js` kiểm tra biểu mẫu phía trình duyệt rồi gửi `POST /api/v1/auth/register`. API chuẩn hóa email, kiểm tra tên và yêu cầu mật khẩu mới từ **15 đến 128 ký tự**. Hai trường email và tên người dùng có ràng buộc duy nhất trong PostgreSQL. Đăng ký thành công trả `201`, tài khoản dùng được ngay.
2. `login.js` gửi email, mật khẩu và lựa chọn **Ghi nhớ tôi** đến `POST /api/v1/auth/login`. Backend tra tài khoản, xác minh mật khẩu và tạo một dòng trong `auth_sessions`. Mật khẩu mới được băm bằng **Argon2id**. Backend vẫn đọc hash bcrypt cũ và có thể nâng cấp hash sau lần đăng nhập hợp lệ.
3. API gửi access token trong JSON và đặt refresh token trong cookie `HttpOnly`. JavaScript giữ access token trong bộ nhớ của trang. Khi gọi API bảo vệ, frontend đính kèm `Authorization: Bearer <access_token>`.
4. Khi tải lại hoặc chuyển trang, JavaScript khôi phục phiên bằng `POST /api/v1/auth/refresh`. Trình duyệt tự gửi cookie. Backend thay refresh token, cập nhật hash đã lưu và trả JWT mới. Nếu khôi phục phiên thất bại, trang hồ sơ đưa khách về đăng nhập.

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant A as FastAPI Auth
    participant P as PostgreSQL
    B->>A: POST /api/v1/auth/login
    A->>P: Tìm tài khoản và tạo phiên sau khi kiểm tra mật khẩu
    A-->>B: Access JWT và cookie refresh
    B->>A: GET /api/v1/auth/me với Bearer JWT
    A->>P: Kiểm tra phiên còn hiệu lực, lấy hồ sơ
    A-->>B: Thông tin người dùng
    Note over B: Sau khi tải lại, access token trong bộ nhớ mất
    B->>A: POST /api/v1/auth/refresh kèm cookie
    A->>P: Kiểm tra và xoay refresh token
    A-->>B: Access JWT mới và cookie refresh mới
```

| Thành phần | Hoạt động |
|---|---|
| **Access JWT** | Hạn mặc định 10 phút, ký HS256. `sub` xác định tài khoản, `sid` xác định phiên. Backend kiểm tra chữ ký, issuer, audience, loại token, hạn và trạng thái phiên trong PostgreSQL. |
| **Refresh token** | Cookie `HttpOnly` dùng cho các route xác thực. Cookie có `SameSite=Lax` và có `Secure` khi origin API dùng HTTPS. PostgreSQL lưu hash của token. |
| **Ghi nhớ tôi** | Phiên có hạn tuyệt đối 30 ngày và cookie có thời hạn. Khi bỏ chọn, cookie thuộc phiên trình duyệt và backend giới hạn phiên tối đa 12 giờ. |
| **Xoay token** | Lần refresh thành công chỉ chấp nhận token hiện tại và cấp token mới. Nếu token đã dùng xuất hiện lại trong khoảng 5 giây, backend có thể trả `409` để hai yêu cầu gần nhau xử lý lại. Sau khoảng đó, dùng lại token đã xoay sẽ thu hồi phiên. |
| **Giới hạn yêu cầu và origin** | Các route ghi của auth kiểm tra `Origin`. Những thao tác như đăng nhập, đăng ký, đổi mật khẩu và OAuth có giới hạn theo cửa sổ thời gian. |
| **Đăng xuất và đổi mật khẩu** | Đăng xuất thu hồi phiên hiện tại. Đăng xuất mọi thiết bị và đổi mật khẩu thu hồi các phiên của tài khoản. Đổi email qua API cần xác nhận mật khẩu hiện tại. |

Frontend dùng Web Locks khi trình duyệt hỗ trợ để điều phối các thao tác phiên giữa tab. `BroadcastChannel` báo các tab cùng origin khi đăng nhập hoặc đăng xuất. Khoảng xử lý refresh và trạng thái phiên vẫn cần kiểm tra trên trình duyệt thật, như kết quả ở [mục 10](#10-kết-quả-kiểm-thử-và-giới-hạn-hiện-tại). [Mã xác thực](../../apps/api/museum_api/modules/auth/service.py) · [Mã JWT](../../apps/api/museum_api/modules/auth/tokens.py) · [Lưu và xoay phiên](../../apps/api/museum_api/modules/auth/session_repository.py) · [Quy trình triển khai xác thực](../operations/deployment.md)

### Đăng nhập và liên kết Google

1. Frontend đọc `GET /api/v1/auth/options` để biết có bật nút Google hay không. Khi chọn nút, API tạo giao dịch OAuth và trả URL sang Google.
2. Luồng dùng **Authorization Code** cùng **PKCE S256**. Backend tạo `state` dùng một lần, cookie ràng buộc trình duyệt, `code_verifier` và `nonce`. Các dữ liệu cần cho callback có thời hạn ngắn và được lưu trong `auth_google_flows`.
3. Google trả mã về `/api/v1/auth/google/callback`. Backend kiểm tra giao dịch, đổi mã lấy token, xác minh ID token và đọc định danh `sub`. Định danh được lưu theo cặp `(provider, subject)`.
4. Tài khoản Google mới cần email đã xác minh. Nếu email đã thuộc tài khoản Đông Sơn, người dùng đăng nhập bằng phương thức hiện có rồi liên kết trong hồ sơ. Sau khi xác định tài khoản, Đông Sơn tạo phiên riêng và cấp JWT/cookie theo cơ chế ở trên. Việc gỡ liên kết cần xác nhận mật khẩu và giữ một phương thức đăng nhập khả dụng.

[Adapter Google OAuth](../../apps/api/museum_api/modules/auth/google.py) · [Controller và callback](../../apps/api/museum_api/modules/auth/controller.py) · [Hợp đồng các route auth](../architecture/api-contract.md#auth)

## 5. Trò chơi và lưu điểm

### Cách mỗi game hoạt động

| Game và mã API | Luật, kỹ thuật và thời điểm lưu |
|---|---|
| **Lật thẻ họa tiết** (`motifhunt`) | Trình duyệt xáo sáu cặp thẻ, cho 120 giây để tìm cặp giống nhau. Ghép đúng được 20 điểm. Từ cặp đúng liên tiếp thứ hai cộng 10 điểm combo. Ghép sai trừ 5 điểm và ngắt combo. Game gửi kết quả khi ghép hết hoặc hết giờ. Trình duyệt cũng giữ thống kê chơi cục bộ của game. |
| **Ghép hình** (`puzzle`) | Ba cấp 4, 6 và 9 mảnh. Mỗi cấp có 60 giây. Pointer Events theo dõi kéo thả. Game so vị trí mảnh và ô đích, tính điểm đúng/sai, combo, thưởng thời gian và thưởng qua cấp. Hoàn thành một cấp mở cấp kế tiếp. Kết quả ván được gửi khi hoàn thành cả ba cấp hoặc hết giờ. |
| **Đúng/Sai** (`codechayquiz`) | Năm chương, mỗi chương năm câu, mặc định 10 giây mỗi câu. Câu đúng được 10 điểm và có thưởng chuỗi đúng. MediaPipe xử lý khung hình webcam ở trình duyệt. Nghiêng trái chọn A, nghiêng phải chọn B. Người chơi cũng có thể bấm nút đáp án khi câu hỏi đã xuất hiện. Luồng bắt đầu hiện đợi camera và mô hình nhận diện sẵn sàng. Kết quả được gửi ở cuối quiz. |

Game Đúng/Sai dùng bộ câu hỏi nằm trong `true-false-quiz.js`. Cơ sở dữ liệu có bảng danh mục, cấp và câu hỏi được seed, còn luồng quiz hiện tại lấy câu hỏi trực tiếp từ JavaScript. Webcam được dùng để tính hướng đầu tại trình duyệt, và payload lưu ván mang số liệu kết quả như số câu đúng, thời gian, chuỗi đúng và chương đã hoàn thành. [Lật thẻ](../../apps/web/scripts/features/games/motif-hunt.js) · [Ghép hình](../../apps/web/scripts/features/games/puzzle.js) · [Đúng/Sai](../../apps/web/scripts/features/games/true-false-quiz.js)

### Từ một ván chơi đến hồ sơ và thứ hạng

```mermaid
flowchart TD
    Play["Trình duyệt kết thúc ván và tính điểm"] --> Send["POST /api/v1/game-sessions/"]
    Send --> Auth["FastAPI kiểm tra JWT và phiên"]
    Auth --> Validate["Service kiểm tra mã game và số liệu"]
    Validate --> Tx["Giao dịch PostgreSQL"]
    Tx --> Session["Thêm một dòng game_sessions"]
    Tx --> Stats["Cập nhật user_game_stats"]
    Tx --> Total["Tính lại users.total_score"]
    Total --> Eval["Tính thứ hạng game và đánh giá thành tựu"]
    Eval --> UI["Game cập nhật kết quả<br/>Hồ sơ và bảng hạng đọc qua API"]
```

Người dùng có thể chơi với tư cách khách. Muốn có bản ghi trên máy chủ, trình duyệt cần một phiên đăng nhập hợp lệ. Backend chọn `user_id` từ phiên, kiểm tra game tồn tại và đang hoạt động, kiểm tra kiểu và giới hạn các số liệu. Bộ tính điểm của từng game nằm ở frontend. API ghi điểm đã được game gửi và tính lại các thống kê tổng hợp.

Trong cùng một giao dịch SQL, repository thêm ván vào `game_sessions`, cập nhật `user_game_stats` bằng `INSERT ... ON CONFLICT`, rồi tính `users.total_score`. Nếu người chơi có nhiều ván cùng một game, các ván đều xuất hiện trong lịch sử. **Tổng điểm xếp hạng cá nhân là tổng điểm cao nhất của từng game**, ví dụ Lật thẻ đạt cao nhất 170 và Ghép hình đạt cao nhất 10 thì tổng là 180. Tổng điểm từng ván trong biểu đồ lại phản ánh hoạt động đã chơi trong khoảng thời gian hiển thị. [Service lưu ván](../../apps/api/museum_api/modules/games/service.py) · [Giao dịch ghi điểm](../../apps/api/museum_api/modules/games/session_repository.py)

## 6. Hồ sơ, bảng xếp hạng và thành tựu

### Hồ sơ cá nhân

Sau khi khôi phục phiên, trang hiển thị tên, email, ảnh đại diện, lớp/nhóm, tổng điểm và game mạnh nhất. JavaScript đọc API bảng xếp hạng, lịch sử chơi và tiến độ để dựng điểm theo game, biểu đồ bảy ngày, lịch sử hoạt động, huy hiệu và nhiệm vụ ngày. Trang có bộ ảnh đại diện có sẵn. Khi chọn một ảnh, frontend lưu giá trị qua API hồ sơ và phân giải một số đường dẫn tài nguyên cũ lúc hiển thị.

Lịch sử API mặc định trả 10 lượt và giới hạn tối đa 50. Biểu đồ lấy các ván đã tải, nhóm theo ngày và cộng điểm của các ván trong ngày. Cách đếm ngày ở phần này dùng múi giờ `Asia/Ho_Chi_Minh`. Chức năng hồ sơ còn có đổi tên, đổi lớp/nhóm, đổi mật khẩu, đăng xuất và quản lý liên kết Google. [Mã trang Hồ sơ](../../apps/web/scripts/features/profile.js) · [API lịch sử](../../apps/api/museum_api/modules/games/service.py)

### Bảng xếp hạng

Trang **Xếp hạng** gọi `GET /api/v1/leaderboard/`. `scope` chọn Tổng hoặc một game, `period` chọn `all`, `week` hoặc `today`, và `group` lọc theo lớp/nhóm. Khi chọn một khoảng hoặc một lớp, SQL lọc ván phù hợp rồi chọn điểm tốt nhất mỗi game trong tập đó. Thứ hạng game ưu tiên điểm cao, rồi xét thời gian và chuỗi đúng. Backend dùng thông tin công khai như tên hiển thị, ảnh đại diện, điểm và huy hiệu để tạo các dòng trong bảng. Nếu có phiên đăng nhập, response bổ sung phần vị trí của người xem.

Ví dụ, có thể xem bảng của Lật thẻ trong tuần bằng `GET /api/v1/leaderboard/?scope=motifhunt&period=week`. Mốc tuần và ngày được tính theo `Asia/Ho_Chi_Minh`. [Mã giao diện bảng xếp hạng](../../apps/web/scripts/features/leaderboard.js) · [Service bộ lọc](../../apps/api/museum_api/modules/leaderboard/service.py) · [SQL xếp hạng](../../apps/api/museum_api/modules/leaderboard/repository.py)

### Huy hiệu và nhiệm vụ

Sau khi lưu ván, backend đánh giá lại các điều kiện thành tựu từ dữ liệu PostgreSQL. Một số điều kiện gồm chơi quiz, hoàn thành đủ ba cấp Ghép hình, đạt chuỗi 10 câu đúng ở quiz hoặc có lượt ở cả ba game. Khi đủ điều kiện, hệ thống thêm liên kết giữa người chơi và huy hiệu vào `user_achievements`. Một khóa duy nhất ngăn việc cấp trùng huy hiệu.

Ba nhiệm vụ ngày là **chơi một ván Lật thẻ**, **hoàn thành ít nhất một cấp Ghép hình** và **tích lũy năm câu quiz đúng**. Hoàn thành cả ba sẽ mở huy hiệu **Sứ giả mỗi ngày**. Tiến độ nhiệm vụ được tính từ lượt chơi trong ngày, còn huy hiệu đã mở là bản ghi lưu lâu dài. [Quy tắc thành tựu](../../apps/api/museum_api/modules/progression/repository.py) · [Nghiệp vụ nhiệm vụ ngày](../../apps/api/museum_api/modules/progression/service.py)

## 7. Chatbox AI Đông Sơn và RAG

RAG là viết tắt của *Retrieval-Augmented Generation*, tức sinh câu trả lời có dùng ngữ cảnh được truy xuất. Trong website này, hệ thống tìm đoạn liên quan từ kho tài liệu của dự án rồi gửi các đoạn đó cùng câu hỏi cho Gemini. Gemini soạn câu trả lời bằng tiếng Việt với mã trích dẫn như `[1]`. JavaScript hiển thị câu trả lời, nút mở nguồn, gợi ý và đánh giá hữu ích.

### Từ tài liệu Markdown đến chỉ mục

```mermaid
flowchart LR
    Docs["Markdown tri thức<br/>kèm metadata YAML"] --> Audit["Đọc và kiểm tra metadata, nội dung"]
    Audit --> Chunk["Chia theo mục và đơn vị ngữ nghĩa"]
    Chunk --> Embed["Gemini tạo embedding tài liệu"]
    Embed --> Index["Chroma lưu vector, đoạn và metadata"]
    Index --> Manifest["Kiểm tra build rồi cập nhật active.json"]
```

Kho tri thức có **25 tài liệu Markdown**, trong đó **23 tài liệu** được đưa vào build active và tạo **204 đoạn**. Nội dung bao gồm hồ sơ hiện vật, kiến thức văn hóa Đông Sơn, cấu tạo, hoa văn, phân loại Heger, kỹ thuật đúc, FAQ và hướng dẫn website. Hai file ngân hàng quiz có `retrieval_enabled: false`. Chúng được giữ trong kho nguồn để tham khảo, với cấu hình loại khỏi truy xuất.

Metadata mô tả ID tài liệu, tiêu đề, chủ đề, thực thể, nhóm tài liệu, nguồn tham khảo, trạng thái duyệt và độ tin cậy. `knowledge_pipeline.py` kiểm tra metadata, phát hiện tài liệu rỗng hoặc trùng và chia nội dung theo tiêu đề, đoạn văn, danh sách hoặc khối hỏi–đáp. Cấu hình active là `balanced`, dùng chunker `semantic-units-v2` với giới hạn cấu hình 1.000 ký tự và chồng lấn một đơn vị. Embedding dùng `gemini-embedding-001`, 768 chiều.

Mỗi lần xây chỉ mục tạo fingerprint từ nội dung và cấu hình. `active.json` trỏ vào bản build phục vụ thực tế, hiện là `rag-v3-b59c44aa3345`. Manifest ghi model, số chiều, số đoạn và các checksum phục vụ đối chiếu. Cache SQLite cho phép tái sử dụng vector của tài liệu đã được tạo. Build V2 và kho hash cũ vẫn có trong repository để quay lui theo cấu hình `RAG_RETRIEVAL_VERSION`. [Kho tri thức](../../apps/api/knowledge/) · [Pipeline](../../apps/api/museum_api/modules/chat/rag/knowledge_pipeline.py) · [Manifest active](../../apps/api/vector_store/chroma_v3/active.json) · [Quản lý kho vector](../../apps/api/vector_store/README.md)

### Khi người dùng gửi một câu hỏi

```mermaid
flowchart TD
    Ask["Chatbox gửi question và lịch sử ngắn"] --> Understand["Chuẩn hóa tiếng Việt, viết lại câu nối tiếp, nhận diện chủ đề"]
    Understand --> Scope{"Được trả lời trong phạm vi?"}
    Scope -->|"Thiếu dữ liệu hoặc ngoài phạm vi"| Fallback["Thông báo thiếu tư liệu"]
    Scope -->|"Có thể tra cứu"| Retrieve["Lọc corpus rồi tìm vector Chroma và từ khóa BM25"]
    Retrieve --> Rank["Gộp hạng, xếp hạng lại và kiểm tra độ tin cậy"]
    Rank --> Context["Chọn tối đa 3 nguồn, tạo ngữ cảnh đánh số"]
    Rank -->|"Ngữ cảnh yếu hoặc rỗng"| Fallback
    Context --> LLM["Gemini soạn câu trả lời"]
    LLM --> Cite["Kiểm tra mã trích dẫn"]
    Cite --> Result["Chuẩn bị câu trả lời, nguồn và gợi ý"]
    Fallback --> Result
    Result --> Log["Thử ghi tương tác PostgreSQL khi bật log"]
    Log --> UI["Trả response để chatbox hiển thị"]
```

1. **Nhận yêu cầu.** Chatbox gọi `POST /api/v1/chat/ask` với câu hỏi và tối đa sáu tin nhắn gần nhất. Lịch sử nằm trong bộ nhớ của trang, vì vậy tải lại hoặc sang trang khác sẽ bắt đầu một cuộc trò chuyện mới. Backend xác thực đầu vào và giới hạn `top_k` ở khoảng 1–10, mặc định 5.
2. **Hiểu câu hỏi.** Bộ xử lý chuẩn hóa Unicode, dấu tiếng Việt cho nhánh từ khóa, một số lỗi gõ và cách gọi tắt. Nó nhận diện thực thể như Ngọc Lũ, Heger hoặc chim Lạc và phân loại câu hỏi theo hướng hiện vật, kiến thức, website, tài khoản/game hoặc ngoài phạm vi. Với câu nối tiếp như “Nó có hoa văn gì?”, backend có thể lấy tên hiện vật từ câu người dùng hỏi trước đó rồi truy xuất lại.
3. **Tìm tài liệu bằng hai cách.** Nhánh semantic biến câu hỏi thành vector rồi tìm các vector gần trong Chroma. Nhánh BM25 xếp hạng theo từ khóa trong danh sách đoạn đã lọc. Ví dụ, từ “Ngọc Lũ” giúp nhánh BM25 nhận ra hồ sơ cụ thể, còn nhánh semantic giúp xử lý câu hỏi diễn đạt khác chữ trong tài liệu. V3 giới hạn tập tìm theo kho `heritage` hoặc `website`, theo nhóm câu hỏi và độ tin cậy.
4. **Gộp và lọc nguồn.** Reciprocal Rank Fusion kết hợp thứ hạng của hai nhánh. Reranker tính lại điểm từ tín hiệu semantic, BM25, từ khóa, thực thể và mức phù hợp với nhóm câu hỏi. Service lọc độ tin cậy và gộp các đoạn cùng tài liệu. Tối đa ba nguồn được dùng làm ngữ cảnh và được đánh số trước khi gửi đến Gemini.
5. **Sinh và hiển thị.** Adapter gọi Gemini với câu hỏi, ngữ cảnh và yêu cầu trích dẫn. Cấu hình mặc định trong mã là `gemini-2.5-flash`, có thể đặt `GEMINI_MODEL`. Backend trả câu trả lời, danh sách nguồn công khai, câu hỏi gợi ý, trạng thái fallback và request ID. Thẻ nguồn gồm tên, trích đoạn và URL, ví dụ đường dẫn đến hồ sơ Ngọc Lũ. Context đầy đủ được ẩn mặc định và bị tắt trên production.
6. **Ghi nhận phản hồi.** Khi bật ghi log và PostgreSQL lưu thành công, response có `interaction_id`. Nút **Hữu ích/Chưa đúng** gửi mã này và lựa chọn đến `POST /api/v1/chat/feedback`. Log ghi câu hỏi đã che một số mẫu nhạy cảm, hash câu hỏi, thông tin đoạn truy xuất, thời gian xử lý và lý do fallback. Lịch sử hội thoại đầy đủ và câu trả lời sinh ra không nằm trong dòng log tương tác này.

Các fallback phụ thuộc vào bước gặp lỗi. Câu ngoài phạm vi hoặc ngữ cảnh yếu nhận thông báo thiếu tư liệu. Nếu không tạo được câu trả lời sau khi đã truy xuất, API có thể giữ lại thẻ nguồn cho người dùng. Nếu lỗi ở bước truy xuất, ví dụ thiếu khóa embedding hoặc provider lỗi, route hỏi có thể trả `503`. `GET /api/v1/chat/status` kiểm tra build Chroma và trạng thái đồng bộ. Sức khỏe của Gemini cần được kiểm tra bằng một câu hỏi thật. [Service chat](../../apps/api/museum_api/modules/chat/service.py) · [Hiểu câu hỏi](../../apps/api/museum_api/modules/chat/rag/query_understanding.py) · [Truy xuất V3](../../apps/api/museum_api/modules/chat/rag/retrieval_v3.py) · [Xếp hạng tài liệu](../../apps/api/museum_api/modules/chat/rag/hybrid_retrieval.py) · [Adapter sinh câu trả lời](../../apps/api/museum_api/infrastructure/ai/gemini_generation.py)

### Ba nơi chứa kiến thức cần phân biệt khi cập nhật

| Muốn thay đổi | Sửa ở đâu |
|---|---|
| Nội dung người dùng đọc trong Tài liệu, Học vui hoặc hồ sơ | HTML và JavaScript tương ứng trong `apps/web`. |
| Câu hỏi và đáp án quiz đang chạy | `apps/web/scripts/features/games/true-false-quiz.js`. |
| Điều chatbot có thể truy xuất và dùng để trả lời | Markdown trong `apps/api/knowledge/`, sau đó validate và build lại chỉ mục V3. Có thể bổ sung câu kiểm thử vào bộ đánh giá. |

Ví dụ, sửa thông tin đăng nhập trong mã auth cần đi kèm kiểm tra tài liệu `knowledge/website/tai_khoan.md`. Việc build đồng bộ xác nhận Chroma khớp với các file Markdown hiện có. Độ đúng của nội dung so với mã cần được đối chiếu riêng. [Tài liệu nguồn về tài khoản](../../apps/api/knowledge/website/tai_khoan.md) · [Hướng dẫn đánh giá RAG](../../evaluation/rag/README.md)

## 8. Dữ liệu nằm ở đâu

| Nơi lưu | Dữ liệu tiêu biểu | Vòng đời và người sử dụng |
|---|---|---|
| **PostgreSQL** | Tài khoản, phiên, danh tính Google, ván chơi, điểm, huy hiệu, log RAG | Phía máy chủ, dùng qua API và duy trì qua các lần mở web. |
| **`apps/api/knowledge/`** | Tư liệu Markdown và metadata YAML | Nguồn biên tập của chatbot, lưu trong repository. |
| **Chroma và manifest** | Văn bản đoạn, metadata, vector, fingerprint và build active | Dữ liệu truy xuất được sinh từ Markdown. Cấu hình active được chọn qua `active.json`. |
| **Cache embedding SQLite** | Vector tài liệu và vector của bộ câu hỏi đánh giá công khai | Cache dùng cho ingest hoặc đánh giá. Câu hỏi chat thật đi theo luồng embedding runtime riêng. |
| **Tệp HTML, JS và assets** | Nội dung trang, bộ câu hỏi quiz, danh mục địa điểm, ảnh, video, GLB | Phục vụ trực tiếp cho trình duyệt. |
| **Bộ nhớ trình duyệt** | Access JWT và lịch sử ngắn của chatbox | Gắn với trang đang mở. Refresh cookie hỗ trợ lấy lại access JWT khi mở trang khác. |
| **`localStorage`** | Tiến độ lộ trình, thống kê Lật thẻ và một số dữ liệu cache phục vụ hồ sơ | Gắn với trình duyệt và origin, có thể mất khi xóa dữ liệu web. |
| **Cookie phiên** | Refresh token và cookie ràng buộc giao dịch Google | Do backend đặt. Trình duyệt tự gửi ở các request phù hợp. |

### Các bảng PostgreSQL chính

| Nhóm | Bảng hoặc view | Ý nghĩa |
|---|---|---|
| Tài khoản | `users` | Tên, email, hash mật khẩu, ảnh, lớp/nhóm và tổng điểm tốt nhất. |
| Phiên | `auth_sessions`, `auth_spent_refresh_tokens` | Phiên đang hoạt động hoặc đã thu hồi, hash refresh hiện tại và các hash đã xoay. |
| Google | `auth_identities`, `auth_google_flows` | Liên kết tài khoản với danh tính Google và các giao dịch OAuth tạm thời. |
| Tần suất auth | `auth_rate_windows` | Số lần thao tác trong một cửa sổ giới hạn. |
| Danh mục trò chơi | `games`, `game_levels`, `game_questions` | Mã trò chơi, cấu hình level và dữ liệu câu hỏi seed của SQL. |
| Lịch sử và tổng hợp | `game_sessions`, `user_game_stats`, `leaderboard_view` | Ván đã đồng bộ, thống kê theo người và game, cùng view hỗ trợ tổng hợp điểm. |
| Thành tựu | `achievements`, `user_achievements` | Danh mục huy hiệu và quan hệ người chơi đã nhận huy hiệu. |
| Chat | `rag_interaction_logs` | Mã tương tác, thông tin truy xuất, fallback, độ trễ và đánh giá phản hồi. |

Một người trong `users` có thể có nhiều phiên và nhiều lượt chơi. Mỗi lượt chơi thuộc một game. `user_game_stats` tổng hợp theo cặp người–game, còn `user_achievements` liên kết người chơi với danh mục huy hiệu. Cài đặt hiện có bật Row Level Security cho `users` và các bảng auth. Trình duyệt gọi FastAPI, và backend dùng role PostgreSQL đã cấu hình để truy cập dữ liệu. [Schema nghiệp vụ](../../apps/api/museum_api/infrastructure/database/schema.sql) · [Schema xác thực](../../apps/api/museum_api/infrastructure/database/auth_schema.sql) · [Pool PostgreSQL](../../apps/api/museum_api/infrastructure/database/connection.py)
## 9. Chạy và vận hành dự án

### Chạy trên máy Windows

Hai tiến trình phục vụ hai phần. API chạy ở cổng **5000**. Máy chủ tĩnh phục vụ `apps/web` ở cổng **5500**. Ví dụ dưới đây chạy từ thư mục gốc repository trong PowerShell.

**Chuẩn bị môi trường lần đầu**

```powershell
Set-Location apps/api
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Điền cấu hình trước khi khởi tạo cơ sở dữ liệu. Lệnh sau áp dụng schema cơ sở, seed và phần auth vào cơ sở dữ liệu được cấu hình. Với database đã có schema nghiệp vụ và chỉ cần cập nhật auth, dùng thêm `--auth-only` theo hướng dẫn triển khai.

```powershell
.\.venv\Scripts\python.exe scripts/init_database.py
```

**Terminal API** tại `apps/api`

```powershell
.\.venv\Scripts\python.exe -m uvicorn asgi:app --host 127.0.0.1 --port 5000 --no-access-log
```

**Terminal Web** tại thư mục gốc repository

```powershell
.\apps\api\.venv\Scripts\python.exe -m http.server 5500 --bind 127.0.0.1 --directory apps/web
```

Sau khi hai tiến trình khởi động, trang chủ ở cổng 5500 và Swagger UI ở cổng 5000. Việc giữ đúng hostname `localhost` giúp origin của web khớp với cấu hình auth mẫu. Ở local, JavaScript gọi API tại cùng hostname và cổng 5000. Ở môi trường triển khai, frontend dùng cùng origin với trang và reverse proxy chuyển tiếp `/api/` tới Uvicorn. [Trang chủ local](http://localhost:5500/) · [Swagger UI local](http://localhost:5000/docs) · [Hướng dẫn dùng Swagger](../operations/swagger-ui.md) · [Hướng dẫn triển khai](../operations/deployment.md)

### Cấu hình cần biết

| Biến môi trường | Dùng để làm gì |
|---|---|
| `DATABASE_URL` | DSN của PostgreSQL, được backend đọc để mở pool kết nối. |
| `JWT_SECRET`, `JWT_ISSUER`, `JWT_AUDIENCE` | Khóa ký và thông tin xác minh JWT của ứng dụng. |
| `APP_ENV`, `APP_DEBUG` | Chọn môi trường và chế độ debug. Cấu hình production yêu cầu HTTPS và các origin phù hợp. |
| `WEB_ORIGIN`, `API_PUBLIC_ORIGIN`, `CORS_ORIGINS` | Xác định origin frontend/backend và danh sách origin được phép. `API_PUBLIC_ORIGIN` cũng tham gia tạo URL callback Google. |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Bật tích hợp Google OAuth/OIDC. Redirect URI phía Google cần khớp URL callback của API. |
| `GEMINI_API_KEY` hoặc `GEMINI_API_KEYS` | Quyền gọi Gemini cho embedding và sinh câu trả lời. Thông tin này nằm ở backend. |
| `RAG_RETRIEVAL_VERSION`, `RAG_CHUNK_CONFIG`, `RAG_EMBEDDING_MODEL`, `RAG_EMBEDDING_DIMENSIONS` | Chọn luồng RAG và định danh build chỉ mục. Thay model hoặc số chiều embedding cần build tương ứng. |
| `GEMINI_MODEL`, `RAG_MIN_CONFIDENCE`, `RAG_LOGGING_ENABLED` | Chọn model trả lời, ngưỡng tin cậy của ngữ cảnh và bật/tắt ghi nhận tương tác. |

File `.env` local được Git bỏ qua. Mẫu cấu hình auth/database nằm trong `.env.example`. Các biến cho Gemini và RAG được hướng dẫn thêm trong README. [Mẫu cấu hình](../../apps/api/.env.example) · [Cấu hình chat trong README](../../README.md#5-chuẩn-bị-rag-cho-chatbox)

### Kiểm tra ứng dụng và cập nhật kho RAG

| Điểm kiểm tra | Kết quả có ý nghĩa gì |
|---|---|
| `GET /health` | FastAPI đang tiếp nhận yêu cầu. Đường này không cần truy vấn PostgreSQL. |
| `GET /docs` và `/openapi.json` | Giao diện và mô tả hợp đồng API. |
| `GET /api/v1/auth/options` | Kiểm tra backend đã bật Google hay chưa. |
| `GET /api/v1/leaderboard/` | Kiểm tra route công khai đọc dữ liệu xếp hạng. |
| `GET /api/v1/chat/status` | Đọc khả năng mở build Chroma, phiên bản, số đoạn và tính đồng bộ. |
| `POST /api/v1/chat/ask` | Một câu hỏi trong phạm vi kiểm tra được luồng embedding, truy xuất và sinh câu trả lời thật. |

Khi chỉnh tài liệu tri thức, chạy từ `apps/api`.

```powershell
.\.venv\Scripts\python.exe scripts/audit_knowledge.py
.\.venv\Scripts\python.exe scripts/ingest_knowledge_v3.py --validate-only
.\.venv\Scripts\python.exe scripts/ingest_knowledge_v3.py --check
```

`--validate-only` kiểm tra kho Markdown. `--check` đối chiếu build hiện dùng với cấu hình và kho gốc. Nếu cần cập nhật build cho `balanced`, chạy tiếp:

```powershell
.\.venv\Scripts\python.exe scripts/ingest_knowledge_v3.py --config balanced
.\.venv\Scripts\python.exe scripts/ingest_knowledge_v3.py --check
```

Lệnh ingest có thể gọi Gemini để tạo vector cho phần cache còn thiếu. Đóng gói triển khai cần mang theo cả `knowledge/`, `active.json` và thư mục build được trỏ tới. Khởi tạo hoặc cập nhật schema là thao tác tường minh qua script. Việc khởi động FastAPI chỉ đăng ký ứng dụng và mở pool khi có yêu cầu đến cơ sở dữ liệu. [Vận hành và triển khai](../operations/deployment.md) · [Script ingest](../../apps/api/scripts/ingest_knowledge_v3.py)

## 10. Kết quả kiểm thử và giới hạn hiện tại

### Những gì đã kiểm chứng

| Nhóm kiểm thử | Kết quả |
|---|---|
| **Web local qua trình duyệt** | Đi qua 15 trang. Kiểm tra các luồng chính của đăng nhập, hồ sơ, lộ trình, Tài liệu, hiện vật, chọn điểm bản đồ, tải/xoay mô hình 3D, Lật thẻ, Ghép hình và chatbox. |
| **Tài khoản** | Kiểm tra biểu mẫu đăng ký, API tạo tài khoản và trả `409` khi trùng, đăng nhập sai/đúng, giữ phiên khi tải lại và chặn hồ sơ sau đăng xuất. Đổi tên, lớp/nhóm, đổi mật khẩu và đăng xuất mọi thiết bị được kiểm tra qua API. |
| **Google** | Backend bật tùy chọn Google và trả URL hợp lệ đến `accounts.google.com`. Test tích hợp kiểm tra luồng OIDC bằng nhà cung cấp giả lập. Bước hoàn tất bằng tài khoản Google thật chưa được kiểm chứng. |
| **Game và PostgreSQL** | Lật đủ sáu cặp nhận 170 điểm. Ghép hình qua cấp một và có một ván hết giờ lưu 10 điểm. Hồ sơ hiển thị hai lượt và tổng 180 điểm. Lượt chơi dùng schema kiểm thử tách riêng. |
| **Chatbox** | Câu hỏi Ngọc Lũ được Gemini thật trả lời có trích dẫn, nguồn mở đúng trang, câu hỏi nối tiếp nhận đúng chủ thể và câu ngoài phạm vi nhận fallback. Phản hồi **Hữu ích** được xác nhận đã ghi trong PostgreSQL kiểm thử. |
| **Bộ test backend** | Chạy `unittest discover` có 79 test qua và 9 test PostgreSQL được bỏ qua mặc định. Chạy riêng suite auth với PostgreSQL đã qua cả 9 test tích hợp đó. Tổng số test khác nhau đã qua là **88**. |
| **RAG V3** | Build active có 204 đoạn và đồng bộ với kho tài liệu. Toàn bộ 120 câu đánh giá retrieval chạy được với embedding Gemini, trong đó có 91 câu có nguồn kỳ vọng và 29 câu cần từ chối. |

### Đọc các chỉ số RAG

| Chỉ số | Kết quả đã chạy | Ý nghĩa |
|---|---:|---|
| **Hit@5** | **100%** | Tất cả 91 câu có thể trả lời đều có ít nhất một nguồn kỳ vọng trong năm kết quả đầu. |
| **Source Recall@5** | **94,51%** | Trung bình hệ thống lấy được 94,51% số nguồn kỳ vọng của mỗi câu trong top 5. Một câu cần nhiều nguồn vẫn có thể thiếu một số nguồn dù được tính là hit. |
| **MRR** | **0,9240** | Trung bình nghịch đảo vị trí của nguồn đúng đầu tiên. Chỉ số càng gần 1 thì nguồn đúng đầu tiên thường nằm càng cao. |
| **Độ chính xác quyết định trả lời** | **100%** | Quyết định chấp nhận/từ chối khớp nhãn của cả 120 câu trong lần chạy, gồm 29 câu cần từ chối. |

Bảng trên phản ánh kết quả chạy local với embedding Gemini và truy xuất hybrid V3. Trình đánh giá truy xuất dùng nhãn nguồn và nhãn có thể trả lời. Nó không gọi Gemini để chấm nội dung từng câu trả lời được sinh ra. Benchmark BM25 offline trên cấu hình `balanced` là một lần đo riêng, đạt Hit@5 91,21% và Source Recall@5 84,07%. Tài liệu đánh giá ghi lại các lần từng bị giới hạn `429`. Lần chạy có khóa Gemini hiện tại đã hoàn thành đủ 120 câu. [Mã trình đánh giá](../../evaluation/rag/run_rag_eval.py) · [Kết quả benchmark BM25](../../evaluation/rag/results/chunking-benchmark-v3.json)

### Các điểm còn mở

| Phát hiện | Ý nghĩa |
|---|---|
| **Một lần người dùng bị đưa về đăng nhập khi chuyển trang.** Backend ghi `refresh_replay` và thu hồi phiên. | Lỗi đã xuất hiện trên trình duyệt kiểm thử. Mã có xử lý xoay refresh và điều phối giữa tab, nhưng điều kiện gây ra trường hợp người dùng hợp lệ bị thu hồi chưa được xác định đầy đủ. |
| **Quiz có thể dừng ở bước khởi tạo camera.** | Lần thử trình duyệt không qua được bước này. Cần môi trường có camera và quyền phù hợp để xác nhận luồng chơi đủ câu và lưu điểm. |
| **Khối “Xếp hạng tuần này” trên trang chủ chứa tên và điểm mẫu.** | Trang Xếp hạng riêng đọc điểm từ API. Hai khu vực có nguồn dữ liệu khác nhau. |
| **Kho RAG còn hướng dẫn tài khoản cũ.** | Ví dụ, tài liệu vẫn mô tả mật khẩu tối thiểu sáu ký tự và lưu token trong Web Storage, trong khi mã đăng nhập hiện dùng giới hạn 15 ký tự và cookie phiên. Chatbot có thể dùng nội dung cũ khi trả lời hướng dẫn. |
| **Câu hỏi hướng dẫn website đôi lúc bị trộn chủ đề.** | Thử nghiệm thực tế với “Xem hồ sơ hiện vật ở đâu?” cho câu trả lời vừa nhắc hồ sơ cá nhân vừa nhắc Tài liệu. Đây là ví dụ phân biệt giữa tìm được nguồn liên quan và diễn giải chính xác ý định. |
| **Kiểm tra mã trích dẫn thực hiện trên toàn câu trả lời.** | Backend xác nhận có ít nhất một mã nguồn hợp lệ và các mã trích dẫn đều thuộc tập nguồn. Nó chưa đối chiếu từng mệnh đề với đoạn nguồn tương ứng. |
| **Hai trường hợp lỗi nhỏ ở chatbox.** | Khi `ask` trả `503`, câu đã nhập bị xóa và lượt lỗi không có nút **Hỏi lại**. API feedback nhận JSON dạng mảng có thể trả `500` thay vì lỗi đầu vào `400`. |

Quy trình CI trong repository chạy test và benchmark offline. Các luồng có phụ thuộc thật như camera, Google, truy xuất semantic Gemini và triển khai công khai được kiểm tra riêng. [Workflow CI](../../.github/workflows/backend-quality.yml) · [Trang chủ và khối xếp hạng](../../apps/web/index.html) · [Khởi tạo camera quiz](../../apps/web/scripts/features/games/true-false-quiz.js) · [Xử lý feedback API](../../apps/api/museum_api/modules/chat/controller.py)

## 11. Tra cứu mã nguồn

### Bắt đầu từ đâu khi cần thay đổi một phần

| Việc cần làm | Đường dẫn đọc hoặc chỉnh đầu tiên |
|---|---|
| Đổi bố cục trang chủ | [index.html](../../apps/web/index.html) và [home.css](../../apps/web/styles/pages/home.css) |
| Đổi nội dung bài học, điều hướng và theo dõi tiến độ | [lo-trinh.html](../../apps/web/pages/lo-trinh.html) và [learning-path.js](../../apps/web/scripts/features/learning-path.js) |
| Thêm hiện vật, địa điểm hoặc mô hình | [artifact-detail.js](../../apps/web/scripts/features/artifact-detail.js), [map.js](../../apps/web/scripts/features/map.js), [museum-3d.js](../../apps/web/scripts/features/museum-3d.js) |
| Sửa đăng nhập, phiên hoặc Google | [auth-ui.js](../../apps/web/scripts/shared/auth-ui.js), [routes auth](../../apps/api/museum_api/modules/auth/routes.py), [session_repository.py](../../apps/api/museum_api/modules/auth/session_repository.py), [google.py](../../apps/api/museum_api/modules/auth/google.py) |
| Sửa luật chơi | [Lật thẻ](../../apps/web/scripts/features/games/motif-hunt.js), [Ghép hình](../../apps/web/scripts/features/games/puzzle.js), [Đúng/Sai](../../apps/web/scripts/features/games/true-false-quiz.js) |
| Sửa cách lưu và cộng điểm | [games/service.py](../../apps/api/museum_api/modules/games/service.py) và [session_repository.py](../../apps/api/museum_api/modules/games/session_repository.py) |
| Sửa bộ lọc bảng xếp hạng hoặc nhiệm vụ ngày | [Module leaderboard](../../apps/api/museum_api/modules/leaderboard/) và [Module progression](../../apps/api/museum_api/modules/progression/) |
| Sửa chatbox, gợi ý và cách mở nguồn | [chatbox-ui.js](../../apps/web/scripts/shared/chatbox-ui.js), [chat/service.py](../../apps/api/museum_api/modules/chat/service.py), [retrieval.py](../../apps/api/museum_api/modules/chat/rag/retrieval.py) |
| Sửa tài liệu, nhận diện câu hỏi hoặc thuật toán truy xuất RAG | [Kho Markdown](../../apps/api/knowledge/), [query_understanding.py](../../apps/api/museum_api/modules/chat/rag/query_understanding.py), [retrieval_v3.py](../../apps/api/museum_api/modules/chat/rag/retrieval_v3.py), [hybrid_retrieval.py](../../apps/api/museum_api/modules/chat/rag/hybrid_retrieval.py) |
| Sửa API, cấu hình hoặc schema database | [asgi.py](../../apps/api/asgi.py), [core/settings.py](../../apps/api/museum_api/core/settings.py), [schema.sql](../../apps/api/museum_api/infrastructure/database/schema.sql) và [auth_schema.sql](../../apps/api/museum_api/infrastructure/database/auth_schema.sql) |

### Các thuật ngữ gặp trong mã

| Thuật ngữ | Cách hiểu trong dự án |
|---|---|
| **Origin và CORS** | Origin là tổ hợp giao thức, hostname và cổng. Hai cổng local tạo hai origin. CORS là cấu hình để trình duyệt biết web ở cổng 5500 được gọi API ở cổng 5000. |
| **JWT và cookie refresh** | JWT là mã dùng trên các request cần xác thực. Cookie refresh giúp trình duyệt xin JWT mới khi trang được tải lại hoặc JWT hết hạn. |
| **Transaction** | Nhóm thao tác SQL được ghi thành công cùng nhau hoặc được quay lui khi lỗi. Lưu game dùng transaction cho ván, thống kê và tổng điểm. |
| **Embedding** | Vector số biểu diễn nội dung để so sánh độ gần về nghĩa. Câu hỏi và đoạn tư liệu phải dùng cùng cấu hình embedding để tìm kiếm trong chỉ mục. |
| **Corpus và chunk** | Corpus là nhóm tài liệu được xét khi tìm kiếm. Chunk là đoạn nhỏ của một tài liệu để hệ thống xếp hạng và đưa vào ngữ cảnh. |
| **Manifest** | File mô tả phiên bản và cấu hình của chỉ mục. `active.json` cho biết bản đang được phục vụ. |
| **Fallback** | Phản hồi thay thế khi câu ngoài phạm vi, ngữ cảnh yếu hoặc một thành phần xử lý gặp lỗi. |

Để lần theo một hành vi cụ thể, mở JavaScript của trang và tìm đường dẫn `fetch` hoặc `authenticatedFetch`. Đối chiếu URL với [hợp đồng API](../architecture/api-contract.md), sau đó đọc `routes.py` và `service.py` của module. Khi cần biết giá trị lưu ở cột nào, đọc repository và schema SQL tương ứng. Với RAG, bắt đầu từ câu hỏi qua `chat/service.py`, sau đó lần lượt kiểm tra intent, nguồn Markdown, build active và adapter Gemini.
