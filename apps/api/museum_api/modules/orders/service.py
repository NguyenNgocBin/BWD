import hashlib
import json
from uuid import uuid4

from . import repository


ORDER_FIELDS = (
    "order_code", "status", "recipient_name", "recipient_phone", "shipping_province",
    "shipping_ward", "shipping_address_line", "shipping_note", "subtotal_vnd",
    "shipping_fee_vnd", "total_vnd", "tracking_code", "status_reason", "created_at", "updated_at",
)
TRANSITIONS = {
    "pending": {"confirmed", "cancelled"},
    "confirmed": {"shipping", "cancelled"},
    "shipping": {"delivered", "returning"},
    "returning": {"returned"},
}


class OrderError(Exception):
    def __init__(self, status, message, code, **details):
        self.status = status
        self.payload = {"message": message, "code": code, **details}


def _public_order(order, items):
    return {**{key: order[key] for key in ORDER_FIELDS}, "items": items}


def _quote(lines, products, shipping_fee):
    by_id = {row["id"]: row for row in products}
    items = []
    for line in lines:
        product = by_id.get(line["product_id"])
        if not product or not product["is_active"] or product["stock_quantity"] < line["quantity"]:
            raise OrderError(409, "Sản phẩm đã hết hàng, thiếu số lượng hoặc đã ngừng bán.",
                             "PRODUCT_UNAVAILABLE", product_id=line["product_id"])
        items.append({
            "product_id": product["id"], "product_name": product["name"],
            "unit_price_vnd": product["price_vnd"], "quantity": line["quantity"],
        })
    subtotal = sum(row["unit_price_vnd"] * row["quantity"] for row in items)
    return {"items": items, "subtotal_vnd": subtotal,
            "shipping_fee_vnd": shipping_fee, "total_vnd": subtotal + shipping_fee}


def quote(lines, shipping_fee):
    with repository.transaction() as cursor:
        products = repository.find_products(cursor, [row["product_id"] for row in lines])
        return _quote(lines, products, shipping_fee)


def create_order(user_id, data, shipping_fee):
    lines = sorted(data["items"], key=lambda row: row["product_id"])
    canonical = {**data, "items": lines}
    fingerprint = hashlib.sha256(json.dumps(canonical, sort_keys=True).encode()).hexdigest()
    with repository.transaction() as cursor:
        # Các lần gửi lại cùng mã phải chờ nhau trước khi kiểm tra tồn kho.
        repository.lock_request(cursor, user_id, data["request_id"])
        existing = repository.find_request(cursor, user_id, data["request_id"])
        if existing:
            if existing["request_fingerprint"] != fingerprint:
                raise OrderError(409, "Mã xác nhận đã được dùng cho một yêu cầu khác.", "REQUEST_CONFLICT")
            return _public_order(existing, repository.get_items(cursor, existing["id"])), False

        products = repository.find_products(cursor, [row["product_id"] for row in lines], lock=True)
        current = _quote(lines, products, shipping_fee)
        prices = [row["unit_price_vnd"] for row in current["items"]]
        expected = [row["unit_price_vnd"] for row in lines]
        if prices != expected or shipping_fee != data["shipping_fee_vnd"]:
            raise OrderError(409, "Giá hoặc phí giao đã thay đổi. Hãy xác nhận báo giá mới.",
                             "QUOTE_CHANGED", quote=current)
        order = repository.insert_order(cursor, {
            **data, **current, "user_id": user_id, "order_code": f"DS-{uuid4().hex.upper()}",
            "request_fingerprint": fingerprint,
        }, current["items"])
        return _public_order(order, repository.get_items(cursor, order["id"])), True


def list_orders(user_id, status, page):
    size = 20
    rows = repository.list_orders(user_id, status, size + 1, (page - 1) * size)
    return {"items": rows[:size], "page": page, "has_next": len(rows) > size}


def get_order(code, user_id):
    with repository.transaction() as cursor:
        order = repository.get_order(cursor, code, user_id)
        if order is None:
            raise OrderError(404, "Không tìm thấy đơn hàng.", "ORDER_NOT_FOUND")
        return _public_order(order, repository.get_items(cursor, order["id"]))


def change_status(code, user_id, status, *, reason=None, tracking_code=None, restock=None):
    if restock is not None and status != "returned":
        raise OrderError(422, "Chỉ nhập số lượng hoàn kho khi đã nhận lại hàng.", "INVALID_RESTOCK")
    with repository.transaction() as cursor:
        # Khóa đơn trước khi kiểm tra trạng thái và hoàn kho trong cùng transaction.
        order = repository.get_order(cursor, code, user_id, lock=True)
        if order is None:
            raise OrderError(404, "Không tìm thấy đơn hàng.", "ORDER_NOT_FOUND")
        allowed = {"cancelled"} if user_id is not None and order["status"] == "pending" else (
            set() if user_id is not None else TRANSITIONS.get(order["status"], set())
        )
        if status not in allowed:
            raise OrderError(409, "Đơn hàng đã đổi trạng thái hoặc không thể thực hiện thao tác này.", "INVALID_STATUS")

        items = repository.get_items(cursor, order["id"])
        if status == "cancelled":
            restock = {item["product_id"]: item["quantity"] for item in items}
        elif status == "returned":
            limits = {item["product_id"]: item["quantity"] for item in items}
            if restock is None or restock.keys() != limits.keys() or any(
                quantity > limits[product_id] for product_id, quantity in restock.items()
            ):
                raise OrderError(422, "Nhập số lượng hoàn kho hợp lệ cho từng sản phẩm.", "INVALID_RESTOCK")
        for product_id, quantity in sorted((restock or {}).items()):
            if quantity and not repository.restock_item(cursor, order["id"], product_id, quantity):
                raise OrderError(409, "Số lượng tồn kho sẽ vượt giới hạn.", "STOCK_LIMIT")
        updated = repository.update_status(cursor, order["id"], status, reason, tracking_code)
        return _public_order(updated, repository.get_items(cursor, order["id"]))
