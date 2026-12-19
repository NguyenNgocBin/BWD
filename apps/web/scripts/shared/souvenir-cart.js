(() => {
    const key = "bwd:souvenir-cart:v1";
    const maxQuantity = 99;
    const maxProducts = 50;
    const priceFormatter = new Intl.NumberFormat("vi-VN", { style: "currency", currency: "VND" });

    function read() {
        try {
            const rows = JSON.parse(sessionStorage.getItem(key) || "[]");
            if (!Array.isArray(rows)) return [];
            const valid = new Map();
            for (const row of rows) {
                if (Number.isSafeInteger(row?.product_id) && row.product_id > 0
                    && Number.isInteger(row.quantity) && row.quantity >= 1 && row.quantity <= maxQuantity) {
                    valid.set(row.product_id, row.quantity);
                }
            }
            return [...valid].slice(0, maxProducts).map(([product_id, quantity]) => ({ product_id, quantity }));
        } catch {
            return [];
        }
    }

    function set(productId, quantity) {
        const items = read().filter((row) => row.product_id !== productId);
        if (!Number.isInteger(quantity) || quantity < 0 || quantity > maxQuantity) {
            throw new Error(`Mỗi sản phẩm có thể chọn từ 1 đến ${maxQuantity} món.`);
        }
        if (quantity > 0) {
            if (items.length >= maxProducts) throw new Error("Giỏ hàng đã có tối đa 50 sản phẩm khác nhau.");
            items.push({ product_id: productId, quantity });
        }
        sessionStorage.setItem(key, JSON.stringify(items));
    }

    // Giỏ giữ mã và số lượng trong phiên tab. Giá luôn được lấy lại từ API.
    window.SouvenirCart = {
        read,
        set,
        add(productId) {
            const current = read().find((row) => row.product_id === productId);
            set(productId, (current?.quantity ?? 0) + 1);
        },
        removePurchased(purchased) {
            for (const row of purchased) {
                const current = read().find((item) => item.product_id === row.product_id);
                if (current) set(row.product_id, Math.max(0, current.quantity - row.quantity));
            }
        },
        count: () => read().reduce((total, row) => total + row.quantity, 0),
        vnd: (value) => priceFormatter.format(value),
        maxQuantity,
    };
})();
