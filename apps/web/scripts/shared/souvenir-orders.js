(() => {
    const statuses = {
        pending: "Chờ xác nhận", confirmed: "Đã xác nhận", shipping: "Đang giao",
        delivered: "Đã giao", cancelled: "Đã hủy", returning: "Chờ trả hàng", returned: "Đã trả hàng",
    };
    const currency = new Intl.NumberFormat("vi-VN", { style: "currency", currency: "VND" });
    const vnd = (amount) => currency.format(amount);

    async function request(path, method = "GET", body) {
        const options = { method };
        if (body !== undefined) {
            options.headers = { "Content-Type": "application/json" };
            options.body = JSON.stringify(body);
        }
        const response = await DongSonAuth.authenticatedFetch(path, options);
        const data = await response.json().catch(() => null);
        if (!response.ok || !data) {
            throw Object.assign(new Error(data?.message || data?.detail || "Không thể tải dữ liệu đơn hàng."),
                { status: data ? response.status : undefined, data });
        }
        return data;
    }

    function text(tag, value) {
        const node = document.createElement(tag);
        node.textContent = value;
        return node;
    }

    function renderAmounts(target, data) {
        const lines = document.createElement("ul");
        for (const item of data.items) {
            lines.append(text("li", `${item.product_name} × ${item.quantity} · ${vnd(item.unit_price_vnd)} / món`));
        }
        target.replaceChildren(lines, text("p", `Tiền hàng: ${vnd(data.subtotal_vnd)}`),
            text("p", `Phí giao: ${vnd(data.shipping_fee_vnd)}`),
            text("strong", `Tổng COD: ${vnd(data.total_vnd)}`));
    }

    function renderOrder(target, order) {
        target.replaceChildren(
            text("h2", order.order_code),
            text("p", statuses[order.status]),
            text("p", `${order.recipient_name} · ${order.recipient_phone}`),
            text("p", [order.shipping_address_line, order.shipping_ward, order.shipping_province].join(", ")),
        );
        if (order.shipping_note) target.append(text("p", order.shipping_note));
        if (order.tracking_code) target.append(text("p", `Mã vận đơn: ${order.tracking_code}`));
        if (order.status_reason) target.append(text("p", order.status_reason));
        const amounts = document.createElement("div");
        renderAmounts(amounts, order);
        target.append(amounts);
    }

    window.SouvenirOrders = { request, text, renderAmounts, renderOrder, statuses, vnd };
})();
