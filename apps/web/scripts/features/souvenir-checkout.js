(() => {
    const cart = window.SouvenirCart;
    const orders = window.SouvenirOrders;
    const status = document.getElementById("checkout-status");
    const form = document.getElementById("checkout-form");
    const summary = document.getElementById("checkout-quote");
    const retry = document.getElementById("checkout-retry");
    const pendingKey = "bwd:souvenir-checkout:pending";
    const login = () => window.location.replace("./login.html?return=souvenir-checkout");
    let userId;
    let quote;
    let pending;
    let busy = false;

    function showQuote(value) {
        quote = value;
        orders.renderAmounts(summary, value);
        summary.hidden = false;
        form.hidden = false;
    }

    async function send() {
        if (busy) return;
        busy = true;
        form.hidden = true;
        retry.hidden = true;
        status.textContent = "Đang xác nhận đơn…";
        try {
            const order = await orders.request("/api/v1/orders", "POST", pending.payload);
            sessionStorage.removeItem(pendingKey);
            cart.removePurchased(pending.payload.items);
            window.location.replace(`./don-hang.html?code=${encodeURIComponent(order.order_code)}`);
        } catch (error) {
            if (error.status === 401) {
                login();
                return;
            }
            if (error.status >= 400 && error.status < 500) {
                const address = pending.payload;
                sessionStorage.removeItem(pendingKey);
                pending = null;
                if (error.data?.code === "QUOTE_CHANGED") {
                    for (const input of form.querySelectorAll("[name]")) input.value = address[input.name] ?? "";
                    showQuote(error.data.quote);
                }
                else if (quote && error.data?.code !== "PRODUCT_UNAVAILABLE") form.hidden = false;
                status.textContent = error.message;
            } else {
                status.textContent = "Chưa xác nhận được kết quả. Hãy kiểm tra lại đơn đã gửi.";
                retry.hidden = false;
            }
        } finally {
            busy = false;
        }
    }

    // Giữ cùng request_id khi mất mạng hoặc tải lại tab để tránh tạo đơn hai lần.
    form.addEventListener("submit", (event) => {
        event.preventDefault();
        if (busy || pending || !quote) return;
        const address = Object.fromEntries(new FormData(form));
        pending = { userId, payload: {
            ...address,
            request_id: crypto.randomUUID(),
            shipping_fee_vnd: quote.shipping_fee_vnd,
            items: quote.items.map(({ product_id, quantity, unit_price_vnd }) => ({ product_id, quantity, unit_price_vnd })),
        }};
        sessionStorage.setItem(pendingKey, JSON.stringify(pending));
        send();
    });
    retry.addEventListener("click", send);

    async function initialize() {
        try {
            const user = await DongSonAuth.loadSession();
            if (!user) return login();
            userId = user.id;
            pending = JSON.parse(sessionStorage.getItem(pendingKey) || "null");
            if (pending?.userId === userId) {
                status.textContent = "Có yêu cầu chưa xác nhận kết quả. Kiểm tra lại để lấy đúng đơn.";
                retry.hidden = false;
                return;
            }
            pending = null;
            sessionStorage.removeItem(pendingKey);
            const items = cart.read();
            if (!items.length) {
                status.textContent = "Giỏ hàng đang trống.";
                return;
            }
            showQuote(await orders.request("/api/v1/orders/quote", "POST", { items }));
            status.textContent = "";
        } catch (error) {
            if (error.status === 401) return login();
            status.textContent = error.message;
        }
    }

    initialize();
})();
