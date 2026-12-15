(() => {
    const list = document.getElementById("artifact-catalog-list");
    const status = document.getElementById("artifact-catalog-status");
    const pagination = document.getElementById("artifact-pagination");
    const previous = document.getElementById("artifact-prev-page");
    const next = document.getElementById("artifact-next-page");
    const pageNumber = document.getElementById("artifact-page-number");
    let currentPage = 1;
    let totalPages = 0;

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
        name.textContent = artifact.name;
        type.textContent = artifact.artifact_type;
        action.textContent = "Xem chi tiết →";
        link.append(image, name, type, action);
        card.append(link);
        return card;
    }

    async function loadCatalog(page = 1) {
        previous.disabled = true;
        next.disabled = true;
        status.textContent = "Đang tải hiện vật…";
        try {
            const response = await fetch(`${DongSonAuth.apiOrigin}/api/v1/artifacts?page=${page}`);
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            const result = await response.json();
            list.replaceChildren(...result.items.map(buildCard));
            currentPage = result.page;
            totalPages = result.total_pages;
            pageNumber.textContent = totalPages > 0 ? `Trang ${currentPage} / ${totalPages}` : "";
            pagination.hidden = currentPage === 1 && totalPages <= 1;
            status.textContent = result.items.length ? "" : currentPage === 1
                ? "Chưa có hiện vật công khai."
                : "Trang này không còn hiện vật. Hãy quay lại trang trước.";
        } catch {
            status.textContent = "Không tải được trang hiện vật. Vui lòng thử lại.";
        } finally {
            previous.disabled = currentPage <= 1;
            next.disabled = currentPage >= totalPages;
        }
    }

    previous.addEventListener("click", () => loadCatalog(currentPage - 1));
    next.addEventListener("click", () => loadCatalog(currentPage + 1));
    loadCatalog();
})();
