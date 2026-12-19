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

    function statusBadge(statusKey) {
        const badge = text("span", statuses[statusKey] || statusKey);
        badge.className = "order-status-badge";
        badge.dataset.status = statusKey;
        return badge;
    }

    function row(className, label, value, tag = "p") {
        const node = document.createElement(tag);
        node.className = className;
        node.append(text("span", label), text("strong", value));
        return node;
    }

    function renderAmounts(target, data) {
        const heading = text("h2", "Chi tiết thanh toán COD");
        const lines = document.createElement("ul");
        lines.className = "souvenir-quote-list";
        for (const item of data.items) {
            const li = document.createElement("li");
            li.append(
                text("span", `${item.product_name} × ${item.quantity}`),
                text("span", vnd(item.unit_price_vnd * item.quantity)),
            );
            lines.append(li);
        }
        target.replaceChildren(
            heading,
            lines,
            row("souvenir-quote-row", "Tiền hàng", vnd(data.subtotal_vnd)),
            row("souvenir-quote-row", "Phí giao hàng COD", vnd(data.shipping_fee_vnd)),
            row("souvenir-quote-total", "Tổng thanh toán COD", vnd(data.total_vnd), "div"),
        );
    }

    function renderOrder(target, order) {
        const meta = document.createElement("div");
        meta.className = "order-detail-meta";
        meta.append(
            text("p", `Người nhận: ${order.recipient_name} · ${order.recipient_phone}`),
            text("p", `Địa chỉ: ${[order.shipping_address_line, order.shipping_ward, order.shipping_province].join(", ")}`),
        );
        if (order.shipping_note) meta.append(text("p", `Ghi chú: ${order.shipping_note}`));
        if (order.tracking_code) meta.append(text("p", `Mã vận đơn: ${order.tracking_code}`));
        if (order.status_reason) meta.append(text("p", `Lý do cập nhật: ${order.status_reason}`));

        const amounts = document.createElement("div");
        renderAmounts(amounts, order);
        target.replaceChildren(
            text("h2", order.order_code),
            statusBadge(order.status),
            meta,
            amounts,
        );
    }

    window.SouvenirOrders = { request, text, statusBadge, renderAmounts, renderOrder, statuses, vnd };
})();
