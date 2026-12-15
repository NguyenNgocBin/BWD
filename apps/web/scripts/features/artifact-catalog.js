(() => {
    const list = document.getElementById("artifact-catalog-list");
    const status = document.getElementById("artifact-catalog-status");
    const pagination = document.getElementById("artifact-pagination");
    const previous = document.getElementById("artifact-prev-page");
    const next = document.getElementById("artifact-next-page");
    const pageNumber = document.getElementById("artifact-page-number");
    const searchForm = document.getElementById("artifact-catalog-search");
    const searchInput = document.getElementById("artifact-search-name");
    let currentPage = 1;
    let totalPages = 0;
    let currentQuery = "";
    let pendingRequest;

    function buildCard(artifact) {
        const card = document.createElement("li");
        const link = document.createElement("a");
        const image = document.createElement("img");
        const name = document.createElement("h3");
        const type = document.createElement("p");
        const action = document.createElement("span");

        link.href = `./hien-vat.html?id=${encodeURIComponent(artifact.slug)}`;
        image.src = artifact.image_url.startsWith("/api/v1/artifacts/images/")
            ? DongSonAuth.apiOrigin + artifact.image_url
            : artifact.image_url;
        image.alt = "";
        image.loading = "lazy";
        image.decoding = "async";
        name.textContent = artifact.name;
        type.textContent = artifact.artifact_type;
        action.textContent = "Xem chi tiết →";
        link.append(image, name, type, action);
        card.append(link);
        return card;
    }

    async function loadCatalog(page = 1, query = currentQuery) {
        pendingRequest?.abort();
        const request = new AbortController();
        pendingRequest = request;
        previous.disabled = true;
        next.disabled = true;
        status.textContent = "Đang tải hiện vật…";
        try {
            const params = new URLSearchParams({ page });
            if (query) params.set("q", query);
            const response = await fetch(`${DongSonAuth.apiOrigin}/api/v1/artifacts?${params}`, {
                signal: request.signal,
            });
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            const result = await response.json();
            if (pendingRequest !== request) return;
            list.replaceChildren(...result.items.map(buildCard));
            currentQuery = query;
            currentPage = result.page;
            totalPages = result.total_pages;
            pageNumber.textContent = totalPages > 0 ? `Trang ${currentPage} / ${totalPages}` : "";
            pagination.hidden = currentPage === 1 && totalPages <= 1;
            status.textContent = result.items.length ? "" : currentPage === 1
                ? (query ? "Không tìm thấy hiện vật có tên phù hợp." : "Chưa có hiện vật công khai.")
                : "Trang này không còn hiện vật. Hãy quay lại trang trước.";
        } catch {
            if (pendingRequest === request) {
                status.textContent = "Không tải được trang hiện vật. Vui lòng thử lại.";
            }
        } finally {
            if (pendingRequest === request) {
                previous.disabled = currentPage <= 1;
                next.disabled = currentPage >= totalPages;
                pendingRequest = undefined;
            }
        }
    }

    previous.addEventListener("click", () => loadCatalog(currentPage - 1));
    next.addEventListener("click", () => loadCatalog(currentPage + 1));
    searchForm.addEventListener("submit", (event) => {
        event.preventDefault();
        loadCatalog(1, searchInput.value.trim());
    });
    searchForm.addEventListener("reset", () => loadCatalog(1, ""));
    loadCatalog();
})();
