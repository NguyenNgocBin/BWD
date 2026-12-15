(() => {
    const list = document.getElementById("souvenir-list");
    const status = document.getElementById("souvenir-status");
    const pagination = document.getElementById("souvenir-pagination");
    const previous = document.getElementById("souvenir-prev");
    const next = document.getElementById("souvenir-next");
    const pageLabel = document.getElementById("souvenir-page");
    const vnd = new Intl.NumberFormat("vi-VN", { style: "currency", currency: "VND" });
    let page = 1;
    let hasNext = false;

    // Giữ số trang đang hiển thị để hai nút điều hướng biết cần tải trang nào.

    function productCard(product) {
        const card = document.createElement("li");
        const image = document.createElement("img");
        const title = document.createElement("h2");
        const description = document.createElement("p");
        const price = document.createElement("strong");
        const availability = document.createElement("span");
        image.src = product.image_url;
        image.alt = product.name;
        image.loading = "lazy";
        image.decoding = "async";
        title.textContent = product.name;
        description.textContent = product.description;
        price.textContent = vnd.format(product.price_vnd);
        availability.textContent = product.stock_quantity > 0 ? "Còn hàng" : "Hết hàng";
        card.className = "souvenir-panel";
        availability.className = "souvenir-availability";
        availability.dataset.available = String(product.stock_quantity > 0);
        card.append(image, title, description, price, availability);
        return card;
    }

    // Mỗi sản phẩm trở thành thẻ có ảnh, mô tả, giá và tình trạng còn hàng.

    async function loadPage(target = 1) {
        previous.disabled = true;
        next.disabled = true;
        status.textContent = "Đang tải sản phẩm…";
        try {
            const response = await fetch(`${DongSonAuth.apiOrigin}/api/v1/souvenirs?page=${target}`);
            if (!response.ok) throw new Error();
            const result = await response.json();
            list.replaceChildren(...result.items.map(productCard));
            page = result.page;
            hasNext = result.has_next;
            pageLabel.textContent = `Trang ${page}`;
            pagination.hidden = page === 1 && !hasNext;
            status.textContent = result.items.length ? "" : "Trang này chưa có sản phẩm.";
        } catch {
            status.textContent = "Không tải được đồ lưu niệm. Vui lòng thử lại.";
        } finally {
            previous.disabled = page === 1;
            next.disabled = !hasNext;
        }
    }

    // Tải thành công thì thay các thẻ bằng trang mới. Nếu tải lỗi, giữ trang đang xem.

    previous.addEventListener("click", () => loadPage(page - 1));
    next.addEventListener("click", () => loadPage(page + 1));
    loadPage();
})();
