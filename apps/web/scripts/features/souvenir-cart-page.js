(() => {
    const cart = window.SouvenirCart;
    const list = document.getElementById("cart-items");
    const status = document.getElementById("cart-status");
    const summary = document.getElementById("cart-summary");
    const subtotal = document.getElementById("cart-subtotal");
    const checkout = document.getElementById("cart-checkout");
    let products = new Map();

    function render() {
        const items = cart.read();
        let ready = items.length > 0;
        let total = 0;
        list.replaceChildren();
        for (const item of items) {
            const product = products.get(item.product_id);
            const row = document.createElement("li");
            row.className = "souvenir-panel";
            const title = document.createElement("h2");
            const info = document.createElement("p");
            title.textContent = product?.name || "Sản phẩm không còn bán";
            const available = Boolean(product && item.quantity <= product.stock_quantity);
            ready &&= available;
            if (product) total += product.price_vnd * item.quantity;
            info.textContent = available
                ? `${cart.vnd(product.price_vnd)} × ${item.quantity}`
                : "Số lượng không còn đáp ứng. Hãy chỉnh giỏ trước khi đặt.";
            const label = document.createElement("label");
            const quantity = document.createElement("input");
            quantity.type = "number";
            quantity.min = "1";
            quantity.max = String(Math.min(cart.maxQuantity, product?.stock_quantity ?? 0));
            quantity.value = String(item.quantity);
            quantity.disabled = Number(quantity.max) === 0;
            label.append("Số lượng ", quantity);
            quantity.addEventListener("change", () => {
                if (!quantity.checkValidity() || !quantity.value) {
                    quantity.reportValidity();
                    quantity.value = String(item.quantity);
                    return;
                }
                cart.set(item.product_id, quantity.valueAsNumber);
                render();
            });
            const remove = document.createElement("button");
            remove.type = "button";
            remove.textContent = "Bỏ khỏi giỏ";
            remove.addEventListener("click", () => {
                cart.set(item.product_id, 0);
                render();
            });
            row.append(title, info, label, remove);
            list.append(row);
        }
        summary.hidden = !items.length;
        checkout.hidden = !ready;
        subtotal.textContent = `Tạm tính: ${cart.vnd(total)}`;
        status.textContent = items.length ? "" : "Giỏ hàng đang trống.";
    }

    async function loadCart() {
        const items = cart.read();
        if (!items.length) {
            render();
            return;
        }
        try {
            const query = new URLSearchParams(items.map(({ product_id }) => ["ids", product_id]));
            const response = await fetch(`${DongSonAuth.apiOrigin}/api/v1/souvenirs/cart-preview?${query}`, { cache: "no-store" });
            if (!response.ok) throw new Error();
            products = new Map((await response.json()).map((product) => [product.id, product]));
            render();
        } catch {
            status.textContent = "Không tải được giá và tồn kho. Hãy tải lại trang để thử lại.";
        }
    }

    loadCart();
})();
