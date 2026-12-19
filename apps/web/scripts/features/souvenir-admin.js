(() => {
    const api = "/api/v1/admin/souvenirs";
    const form = document.getElementById("souvenir-form");
    const status = document.getElementById("souvenir-admin-status");
    const title = document.getElementById("souvenir-form-title");
    const cancel = document.getElementById("souvenir-cancel-edit");
    const stockField = document.getElementById("souvenir-initial-stock");
    const inventory = document.getElementById("souvenir-inventory");
    const list = document.getElementById("souvenir-admin-list");
    const toast = window.SouvenirUI?.toast;
    const vnd = new Intl.NumberFormat("vi-VN", { style: "currency", currency: "VND" });
    let productId = null;
    let busy = false;

    // productId chọn chế độ thêm hoặc sửa. busy ngăn gửi hai thao tác ghi cùng lúc.

    async function request(path, method = "GET", payload) {
        const options = { method };
        if (payload !== undefined) {
            options.headers = { "Content-Type": "application/json" };
            options.body = JSON.stringify(payload);
        }
        const response = await DongSonAuth.authenticatedFetch(path, options);
        const data = await response.json().catch(() => ({}));
        if (response.status === 401) throw new Error("Hãy đăng nhập để quản lý sản phẩm.");
        if (!response.ok) throw new Error(data.detail || data.message || "Thao tác thất bại.");
        return data;
    }

    // authenticatedFetch dùng phiên hiện tại. Backend kiểm tra quyền trên mỗi yêu cầu.

    function resetForm() {
        productId = null;
        form.reset();
        stockField.hidden = false;
        form.elements.stock_quantity.disabled = false;
        title.textContent = "Thêm sản phẩm";
        cancel.hidden = true;
    }

    // Đưa form về chế độ thêm và mở lại ô tồn kho ban đầu.

    function edit(product) {
        productId = product.id;
        for (const name of ["name", "description", "image_url", "price_vnd"]) {
            form.elements.namedItem(name).value = product[name];
        }
        form.elements.is_active.checked = product.is_active;
        stockField.hidden = true;
        form.elements.stock_quantity.disabled = true;
        title.textContent = `Sửa ${product.name}`;
        cancel.hidden = false;
        form.elements.namedItem("name").focus();
    }

    // Điền dữ liệu từ dòng đã chọn. Khi sửa, ô tồn kho ban đầu bị loại khỏi dữ liệu gửi.

    function productRow(product) {
        const row = document.createElement("li");
        const head = document.createElement("div");
        const img = document.createElement("img");
        const info = document.createElement("div");
        const name = document.createElement("h3");
        const meta = document.createElement("div");
        const price = document.createElement("strong");
        const stock = document.createElement("span");
        const editButton = document.createElement("button");
        const stockForm = document.createElement("form");
        const label = document.createElement("label");
        const delta = document.createElement("input");
        const apply = document.createElement("button");
        row.className = "souvenir-panel souvenir-admin-card";
        head.className = "souvenir-admin-head";
        img.src = product.image_url;
        img.alt = product.name;
        img.loading = "lazy";
        name.textContent = product.name;
        meta.className = "souvenir-admin-meta";
        price.textContent = vnd.format(product.price_vnd);
        stock.className = "souvenir-availability";
        stock.dataset.available = String(product.stock_quantity > 0 && product.is_active);
        stock.textContent = `Tồn ${product.stock_quantity} · ${product.is_active ? "Đang bán" : "Đã ẩn"}`;
        meta.append(price, stock);
        info.append(name, meta);
        head.append(img, info);
        editButton.type = "button";
        editButton.textContent = "Sửa thông tin";
        editButton.addEventListener("click", () => { if (!busy) edit(product); });
        delta.type = "number";
        delta.step = "1";
        delta.required = true;
        label.append("Điều chỉnh tồn (+/−) ", delta);
        apply.type = "submit";
        apply.textContent = "Cập nhật tồn";
        stockForm.className = "souvenir-actions";
        stockForm.append(label, apply);
        stockForm.addEventListener("submit", (event) => {
            event.preventDefault();
            if (delta.valueAsNumber === 0) {
                status.textContent = "Mức điều chỉnh phải khác 0.";
                toast?.("Mức điều chỉnh phải khác 0.", { variant: "error" });
                delta.focus();
                return;
            }
            runMutation(apply, async () => {
                await request(`${api}/${product.id}/stock`, "PATCH", { delta: delta.valueAsNumber });
                delta.value = "";
            }, "Đã cập nhật tồn kho.");
        });
        row.append(head, editButton, stockForm);
        return row;
    }

    // Form chỉnh kho gửi mức tăng hoặc giảm so với số tồn hiện có.

    async function loadProducts() {
        const products = await request(api);
        list.replaceChildren(...products.map(productRow));
        inventory.hidden = products.length === 0;
        form.hidden = false;
        return products.length;
    }

    // Giao diện quản trị chỉ hiện sau khi API cho phép đọc danh sách.

    async function runMutation(button, action, confirmation) {
        if (busy) return;
        busy = true;
        button.disabled = true;
        status.textContent = "Đang lưu…";
        try {
            await action();
            status.textContent = confirmation;
            toast?.(confirmation);
            await loadProducts().catch(() => {
                status.textContent = `${confirmation} Hãy tải lại trang để xem danh sách mới.`;
            });
        } catch (error) {
            status.textContent = error.message;
            toast?.(error.message, { variant: "error" });
        } finally {
            button.disabled = false;
            busy = false;
        }
    }

    // Tải lại bảng sau thao tác ghi. Khi tải bảng lỗi sau khi lưu, vẫn báo thao tác lưu thành công.

    form.addEventListener("submit", (event) => {
        event.preventDefault();
        const payload = Object.fromEntries(new FormData(form));
        payload.price_vnd = Number(payload.price_vnd);
        payload.is_active = form.elements.is_active.checked;
        if (productId === null) payload.stock_quantity = Number(payload.stock_quantity);
        const path = productId === null ? api : `${api}/${productId}`;
        const method = productId === null ? "POST" : "PUT";
        runMutation(event.submitter || form.querySelector('[type="submit"]'), async () => {
            await request(path, method, payload);
            resetForm();
        }, "Đã lưu sản phẩm.");
    });
    // Chuyển giá và tồn sang số, rồi chọn POST hoặc PUT dựa trên ID hiện tại.

    cancel.addEventListener("click", () => { if (!busy) resetForm(); });

    // Hủy sửa đưa form về chế độ thêm mà vẫn giữ dữ liệu trên server.

    loadProducts()
        .then((count) => { status.textContent = count ? "" : "Chưa có sản phẩm."; })
        .catch((error) => { status.textContent = error.message; });
})();
