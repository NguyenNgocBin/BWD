(() => {
    const cart = window.SouvenirCart;
    const ui = window.SouvenirUI;
    const list = document.getElementById("cart-items");
    const status = document.getElementById("cart-status");
    const emptyPanel = document.getElementById("cart-empty");
    const layout = document.getElementById("cart-layout");
    const summary = document.getElementById("cart-summary");
    const subtotal = document.getElementById("cart-subtotal");
    const checkout = document.getElementById("cart-checkout");
    let products = new Map();

    function syncSummary() {
        const items = cart.read();
        let ready = items.length > 0;
        let total = 0;
        for (const item of items) {
            const product = products.get(item.product_id);
            const available = Boolean(product && item.quantity <= product.stock_quantity);
            ready &&= available;
            if (product) total += product.price_vnd * item.quantity;
        }
        const isEmpty = items.length === 0;
        if (emptyPanel) emptyPanel.hidden = !isEmpty;
        if (layout) layout.hidden = isEmpty;
        summary.hidden = isEmpty;
        checkout.hidden = !ready;
        subtotal.textContent = cart.vnd(total);
        status.textContent = "";
    }

    function render() {
        const items = cart.read();
        list.replaceChildren();
        for (const item of items) {
            const product = products.get(item.product_id);
            const row = document.createElement("li");
            row.className = "souvenir-panel souvenir-cart-item";

            const thumb = document.createElement("div");
            thumb.className = "souvenir-cart-thumb";
            if (product?.image_url) {
                const img = document.createElement("img");
                img.src = product.image_url;
                img.alt = product.name;
                img.loading = "lazy";
                thumb.append(img);
            }

            const body = document.createElement("div");
            body.className = "souvenir-cart-body";

            const head = document.createElement("div");
            head.className = "souvenir-cart-head";
            const title = document.createElement("h2");
            title.textContent = product?.name || "Sản phẩm không còn bán";

            const remove = document.createElement("button");
            remove.type = "button";
            remove.className = "souvenir-remove-btn";
            remove.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M10 11v6M14 11v6M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12M9 7V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v3"/></svg><span>Bỏ</span>';
            remove.addEventListener("click", () => {
                const savedQty = cart.read().find((entry) => entry.product_id === item.product_id)?.quantity ?? item.quantity;
                cart.set(item.product_id, 0);
                render();
                ui?.toast(`Đã bỏ ${product?.name || "sản phẩm"} khỏi giỏ.`, {
                    undo: () => {
                        cart.set(item.product_id, savedQty);
                        render();
                    },
                    undoneText: "Đã khôi phục sản phẩm",
                });
            });
            head.append(title, remove);

            const available = Boolean(product && item.quantity <= product.stock_quantity);
            const info = document.createElement("p");
            info.className = `souvenir-cart-meta${available ? "" : " is-warning"}`;
            info.textContent = available
                ? `${cart.vnd(product.price_vnd)} / món · Còn ${product.stock_quantity} trong kho`
                : "Số lượng không còn đáp ứng. Hãy chỉnh giỏ trước khi đặt.";

            const maxAllowed = Math.min(cart.maxQuantity, product?.stock_quantity ?? 0);
            if (ui?.createQuantityStepper) {
                const stepper = ui.createQuantityStepper({
                    value: item.quantity,
                    min: 1,
                    max: Math.max(1, maxAllowed),
                    unitPrice: product?.price_vnd ?? 0,
                    formatPrice: cart.vnd,
                    disabled: maxAllowed === 0,
                    onChange(nextQty) {
                        cart.set(item.product_id, nextQty);
                        const nowOk = Boolean(product && nextQty <= product.stock_quantity);
                        info.className = `souvenir-cart-meta${nowOk ? "" : " is-warning"}`;
                        info.textContent = nowOk
                            ? `${cart.vnd(product.price_vnd)} / món · Còn ${product.stock_quantity} trong kho`
                            : "Số lượng không còn đáp ứng. Hãy chỉnh giỏ trước khi đặt.";
                        syncSummary();
                    },
                });
                body.append(head, info, stepper);
            } else {
                const label = document.createElement("label");
                const quantity = document.createElement("input");
                quantity.type = "number";
                quantity.min = "1";
                quantity.max = String(maxAllowed);
                quantity.value = String(item.quantity);
                quantity.disabled = maxAllowed === 0;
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
                body.append(head, info, label);
            }

            row.append(thumb, body);
            list.append(row);
        }
        syncSummary();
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
