(() => {
    const ui = window.SouvenirOrders;
    const toast = window.SouvenirUI?.toast;
    const admin = Boolean(document.querySelector("[data-orders-admin]"));
    const api = admin ? "/api/v1/admin/orders" : "/api/v1/orders";
    const code = new URLSearchParams(location.search).get("code");
    const doneSteps = document.getElementById("order-done-steps");
    const status = document.getElementById("orders-status");
    const login = document.getElementById("orders-login");
    const detail = document.getElementById("order-detail");
    const list = document.getElementById("orders-list");
    const filter = document.getElementById("orders-filter");
    const navigation = document.getElementById("orders-pagination");
    const previous = document.getElementById("orders-prev");
    const next = document.getElementById("orders-next");
    const pageLabel = document.getElementById("orders-page");
    const actions = {
        pending: [["confirmed", "Xác nhận đơn"], ["cancelled", "Hủy đơn"]],
        confirmed: [["shipping", "Bàn giao hàng"], ["cancelled", "Hủy đơn"]],
        shipping: [["delivered", "Đã giao và thu COD"], ["returning", "Giao thất bại"]],
        returning: [["returned", "Đã nhận lại hàng"]],
    };
    let page = 1;
    let hasNext = false;
    let busy = false;
    let listRequest = 0;

    function showError(error) {
        status.textContent = error.message;
        login.hidden = error.status !== 401;
    }

    function orderCard(order) {
        const card = ui.text("li", "");
        const link = ui.text("a", order.order_code);
        link.href = `?code=${encodeURIComponent(order.order_code)}`;
        link.className = "order-card-code";
        const total = ui.text("strong", ui.vnd(order.total_vnd));
        total.className = "order-card-total";
        card.className = "souvenir-panel order-card";
        card.append(link, ui.statusBadge(order.status), total);
        return card;
    }

    async function loadPage(target = 1) {
        const requestId = ++listRequest;
        previous.disabled = next.disabled = true;
        const params = new URLSearchParams({ page: target });
        if (filter?.value) params.set("status", filter.value);
        try {
            const result = await ui.request(`${api}?${params}`);
            if (requestId !== listRequest) return;
            page = result.page;
            hasNext = result.has_next;
            list.replaceChildren(...result.items.map(orderCard));
            navigation.hidden = page === 1 && !hasNext;
            pageLabel.textContent = `Trang ${page}`;
            status.textContent = result.items.length ? "" : "Trang này chưa có đơn hàng.";
        } catch (error) {
            if (requestId === listRequest) showError(error);
        } finally {
            if (requestId === listRequest) {
                previous.disabled = page === 1;
                next.disabled = !hasNext;
            }
        }
    }

    async function change(order, target, payload, button) {
        if (busy) return;
        if (target === "cancelled" && !window.confirm("Hủy đơn hàng này?")) return;
        busy = true;
        button.disabled = true;
        try {
            const path = `${api}/${encodeURIComponent(order.order_code)}`;
            const updated = admin
                ? await ui.request(`${path}/status`, "PATCH", { status: target, ...payload })
                : await ui.request(`${path}/cancel`, "POST");
            showDetail(updated);
            status.textContent = "Đã cập nhật đơn hàng.";
            toast?.("Đã cập nhật trạng thái đơn hàng.");
        } catch (error) {
            showError(error);
            toast?.(error.message, { variant: "error" });
        } finally {
            button.disabled = false;
            busy = false;
        }
    }

    function actionForm(order, target, caption) {
        const form = document.createElement("form");
        const button = ui.text("button", caption);
        button.type = "submit";
        form.className = "souvenir-actions";
        const controls = [];
        if (admin && ["shipping", "returning", "cancelled"].includes(target)) {
            const label = ui.text("label", target === "shipping" ? "Mã vận đơn " : "Lý do ");
            const input = document.createElement("input");
            const key = target === "shipping" ? "tracking_code" : "reason";
            input.maxLength = target === "shipping" ? 150 : 250;
            label.append(input);
            form.append(label);
            controls.push([key, input]);
        }
        const restock = order.items.map((item) => {
            if (target !== "returned") return null;
            const label = ui.text("label", `Nhập lại kho · ${item.product_name} `);
            const input = document.createElement("input");
            input.type = "number";
            input.min = "0";
            input.max = String(item.quantity);
            input.value = "0";
            input.required = true;
            label.append(input);
            form.append(label);
            return [item.product_id, input];
        }).filter(Boolean);
        form.append(button);
        form.addEventListener("submit", (event) => {
            event.preventDefault();
            const payload = Object.fromEntries(controls.map(([key, input]) => [key, input.value.trim() || null]));
            if (target === "returned") payload.restock = Object.fromEntries(restock.map(([id, input]) => [id, input.valueAsNumber]));
            change(order, target, payload, button);
        });
        return form;
    }

    function showDetail(order) {
        ui.renderOrder(detail, order);
        detail.hidden = false;
        const back = ui.text("a", "← Danh sách đơn");
        back.href = location.pathname;
        detail.prepend(back);
        const available = admin ? actions[order.status] : order.status === "pending" ? [["cancelled", "Hủy đơn"]] : [];
        for (const [target, caption] of available ?? []) detail.append(actionForm(order, target, caption));
    }

    if (code) {
        if (filter) filter.closest(".souvenir-toolbar").hidden = true;
        if (doneSteps) doneSteps.hidden = false;
        ui.request(`${api}/${encodeURIComponent(code)}`).then((order) => {
            showDetail(order);
            status.textContent = "";
        }).catch(showError);
    } else {
        if (filter) {
            for (const [value, label] of Object.entries(ui.statuses)) {
                const option = ui.text("option", label);
                option.value = value;
                filter.append(option);
            }
            filter.addEventListener("change", () => loadPage(1));
        }
        previous.addEventListener("click", () => loadPage(page - 1));
        next.addEventListener("click", () => loadPage(page + 1));
        loadPage();
    }
})();
