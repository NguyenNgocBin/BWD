from contextlib import contextmanager
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from asgi import app
from museum_api.modules.auth.middleware import require_user
from museum_api.modules.orders import service as order_service
from museum_api.modules.souvenirs import service as souvenir_service


@contextmanager
def _fake_transaction():
    yield object()


class SouvenirCatalogAndAdminTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(app.dependency_overrides.pop, require_user, None)

    def test_public_catalog_paginates_eight_items(self):
        rows = [
            {
                "id": idx,
                "slug": f"sp-{idx}",
                "name": f"Sản phẩm {idx}",
                "description": "",
                "image_url": "/assets/images/TrongDong.png",
                "price_vnd": 50_000,
                "stock_quantity": 5,
                "is_active": True,
            }
            for idx in range(1, 10)
        ]
        with patch.object(souvenir_service.repository, "list_active", return_value=rows) as list_active:
            response = self.client.get("/api/v1/souvenirs?page=2")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(len(payload["items"]), 8)
        self.assertEqual(payload["page"], 2)
        self.assertTrue(payload["has_next"])
        list_active.assert_called_once_with(9, 8)

    def test_cart_preview_validates_ids_and_returns_products(self):
        self.assertEqual(self.client.get("/api/v1/souvenirs/cart-preview").status_code, 422)
        sample = [{"id": 1, "slug": "sp-1", "name": "SP 1", "description": "", "image_url": "/assets/images/TrongDong.png", "price_vnd": 59_000, "stock_quantity": 10, "is_active": True}]
        with patch.object(souvenir_service.repository, "list_cart_products", return_value=sample) as preview:
            response = self.client.get("/api/v1/souvenirs/cart-preview?ids=1&ids=2")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), sample)
        preview.assert_called_once_with([1, 2])

    def test_admin_souvenirs_require_auth_and_admin_role(self):
        self.assertEqual(self.client.get("/api/v1/admin/souvenirs").status_code, 401)
        app.dependency_overrides[require_user] = lambda: SimpleNamespace(id=2, is_admin=False)
        self.assertEqual(self.client.get("/api/v1/admin/souvenirs").status_code, 403)

    def test_create_product_generates_vietnamese_slug_and_handles_conflict(self):
        app.dependency_overrides[require_user] = lambda: SimpleNamespace(id=1, is_admin=True)
        body = {
            "name": "Trống đồng Đông Sơn",
            "description": "Mô hình thu nhỏ",
            "image_url": "/assets/images/TrongDong.png",
            "price_vnd": 120_000,
            "stock_quantity": 5,
            "is_active": True,
        }
        created = {"id": 10, "slug": "trong-dong-dong-son", **body}
        with patch.object(souvenir_service.repository, "insert_product", return_value=created) as insert:
            response = self.client.post("/api/v1/admin/souvenirs", json=body)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["slug"], "trong-dong-dong-son")
        insert.assert_called_once_with("trong-dong-dong-son", body)

        with patch.object(souvenir_service.repository, "insert_product", return_value=None):
            conflict = self.client.post("/api/v1/admin/souvenirs", json=body)
        self.assertEqual(conflict.status_code, 409)

    def test_create_product_rejects_unsafe_image_urls(self):
        app.dependency_overrides[require_user] = lambda: SimpleNamespace(id=1, is_admin=True)
        for bad_url in ("http://example.com/a.png", "/assets/../secret.png", "javascript:alert(1)"):
            response = self.client.post("/api/v1/admin/souvenirs", json={
                "name": "Sản phẩm thử",
                "image_url": bad_url,
                "price_vnd": 10_000,
            })
            self.assertEqual(response.status_code, 422, bad_url)

    def test_adjust_stock_validates_delta_not_found_and_conflict(self):
        app.dependency_overrides[require_user] = lambda: SimpleNamespace(id=1, is_admin=True)
        self.assertEqual(self.client.patch("/api/v1/admin/souvenirs/1/stock", json={"delta": 0}).status_code, 422)

        with patch.object(souvenir_service.repository, "adjust_stock", return_value=None), \
             patch.object(souvenir_service.repository, "product_exists", return_value=False):
            self.assertEqual(self.client.patch("/api/v1/admin/souvenirs/99/stock", json={"delta": -1}).status_code, 404)

        with patch.object(souvenir_service.repository, "adjust_stock", return_value=None), \
             patch.object(souvenir_service.repository, "product_exists", return_value=True):
            self.assertEqual(self.client.patch("/api/v1/admin/souvenirs/1/stock", json={"delta": -50}).status_code, 409)

        updated = {"id": 1, "slug": "sp-1", "name": "SP 1", "description": "", "image_url": "/assets/images/TrongDong.png", "price_vnd": 50_000, "stock_quantity": 7, "is_active": True}
        with patch.object(souvenir_service.repository, "adjust_stock", return_value=updated):
            ok = self.client.patch("/api/v1/admin/souvenirs/1/stock", json={"delta": 2})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json()["stock_quantity"], 7)


class SouvenirOrderContractTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(app.dependency_overrides.pop, require_user, None)

    def test_order_lists_require_user_and_admin(self):
        self.assertEqual(self.client.get("/api/v1/orders").status_code, 401)
        app.dependency_overrides[require_user] = lambda: SimpleNamespace(id=1, is_admin=False)
        self.assertEqual(self.client.get("/api/v1/admin/orders").status_code, 403)

    def test_quote_rejects_duplicate_product_ids(self):
        app.dependency_overrides[require_user] = lambda: SimpleNamespace(id=1, is_admin=False)
        with patch.object(order_service, "quote") as quote:
            response = self.client.post("/api/v1/orders/quote", json={
                "items": [{"product_id": 1, "quantity": 1}, {"product_id": 1, "quantity": 2}],
            })
        self.assertEqual(response.status_code, 422)
        quote.assert_not_called()

    def test_quote_computes_totals_and_rejects_unavailable_stock(self):
        app.dependency_overrides[require_user] = lambda: SimpleNamespace(id=1, is_admin=False)
        products = [{"id": 1, "name": "Móc khóa", "price_vnd": 59_000, "stock_quantity": 3, "is_active": True}]
        with patch.object(order_service.repository, "transaction", _fake_transaction), \
             patch.object(order_service.repository, "find_products", return_value=products):
            ok = self.client.post("/api/v1/orders/quote", json={"items": [{"product_id": 1, "quantity": 2}]})
            short = self.client.post("/api/v1/orders/quote", json={"items": [{"product_id": 1, "quantity": 5}]})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json()["subtotal_vnd"], 118_000)
        self.assertEqual(ok.json()["total_vnd"], 118_000 + app.state.souvenir_shipping_fee_vnd)
        self.assertEqual(short.status_code, 409)
        self.assertEqual(short.json()["code"], "PRODUCT_UNAVAILABLE")

    def test_create_order_detects_quote_change_and_idempotency_conflict(self):
        app.dependency_overrides[require_user] = lambda: SimpleNamespace(id=5, is_admin=False)
        request_id = str(uuid4())
        payload = {
            "items": [{"product_id": 1, "quantity": 2, "unit_price_vnd": 50_000}],
            "request_id": request_id,
            "shipping_fee_vnd": app.state.souvenir_shipping_fee_vnd,
            "recipient_name": "Nguyễn Văn A",
            "recipient_phone": "0912345678",
            "shipping_province": "Đà Nẵng",
            "shipping_ward": "Hòa Quý",
            "shipping_address_line": "470 Trần Đại Nghĩa",
            "shipping_note": "",
        }
        changed_products = [{"id": 1, "name": "Móc khóa", "price_vnd": 59_000, "stock_quantity": 10, "is_active": True}]
        with patch.object(order_service.repository, "transaction", _fake_transaction), \
             patch.object(order_service.repository, "lock_request"), \
             patch.object(order_service.repository, "find_request", return_value=None), \
             patch.object(order_service.repository, "find_products", return_value=changed_products):
            changed = self.client.post("/api/v1/orders", json=payload)
        self.assertEqual(changed.status_code, 409)
        self.assertEqual(changed.json()["code"], "QUOTE_CHANGED")
        self.assertEqual(changed.json()["quote"]["subtotal_vnd"], 118_000)

        with patch.object(order_service.repository, "transaction", _fake_transaction), \
             patch.object(order_service.repository, "lock_request"), \
             patch.object(order_service.repository, "find_request", return_value={"id": 1, "request_fingerprint": "0" * 64}):
            conflict = self.client.post("/api/v1/orders", json=payload)
        self.assertEqual(conflict.status_code, 409)
        self.assertEqual(conflict.json()["code"], "REQUEST_CONFLICT")

    def test_customer_cancel_allowed_only_for_pending_and_restocks_items(self):
        app.dependency_overrides[require_user] = lambda: SimpleNamespace(id=7, is_admin=False)
        base_order = {
            "id": 11, "order_code": "DS-1", "status": "pending", "recipient_name": "A",
            "recipient_phone": "0912345678", "shipping_province": "DN", "shipping_ward": "HQ",
            "shipping_address_line": "470", "shipping_note": "", "subtotal_vnd": 59_000,
            "shipping_fee_vnd": 25_000, "total_vnd": 84_000, "tracking_code": None,
            "status_reason": None, "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z",
        }
        items = [{"product_id": 1, "product_name": "Móc khóa", "unit_price_vnd": 59_000, "quantity": 2, "restocked_quantity": 0}]
        cancelled_order = {**base_order, "status": "cancelled", "status_reason": "Khách yêu cầu hủy."}

        with patch.object(order_service.repository, "transaction", _fake_transaction), \
             patch.object(order_service.repository, "get_order", return_value=base_order), \
             patch.object(order_service.repository, "get_items", return_value=items), \
             patch.object(order_service.repository, "restock_item", return_value=True) as restock, \
             patch.object(order_service.repository, "update_status", return_value=cancelled_order):
            ok = self.client.post("/api/v1/orders/DS-1/cancel")
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json()["status"], "cancelled")
        restock.assert_called_once()

        confirmed_order = {**base_order, "status": "confirmed"}
        with patch.object(order_service.repository, "transaction", _fake_transaction), \
             patch.object(order_service.repository, "get_order", return_value=confirmed_order):
            blocked = self.client.post("/api/v1/orders/DS-1/cancel")
        self.assertEqual(blocked.status_code, 409)
        self.assertEqual(blocked.json()["code"], "INVALID_STATUS")

    def test_admin_cannot_submit_restock_while_confirming(self):
        app.dependency_overrides[require_user] = lambda: SimpleNamespace(id=1, is_admin=True)
        with patch.object(order_service.repository, "transaction") as transaction:
            response = self.client.patch("/api/v1/admin/orders/DS-DEMO/status", json={
                "status": "confirmed", "restock": {"1": 1},
            })
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["code"], "INVALID_RESTOCK")
        transaction.assert_not_called()

    def test_admin_returned_validates_restock_bounds(self):
        app.dependency_overrides[require_user] = lambda: SimpleNamespace(id=1, is_admin=True)
        returning_order = {"id": 12, "order_code": "DS-2", "status": "returning"}
        items = [{"product_id": 1, "product_name": "Móc khóa", "unit_price_vnd": 59_000, "quantity": 2, "restocked_quantity": 0}]
        with patch.object(order_service.repository, "transaction", _fake_transaction), \
             patch.object(order_service.repository, "get_order", return_value=returning_order), \
             patch.object(order_service.repository, "get_items", return_value=items):
            too_much = self.client.patch("/api/v1/admin/orders/DS-2/status", json={
                "status": "returned", "restock": {"1": 3},
            })
        self.assertEqual(too_much.status_code, 422)
        self.assertEqual(too_much.json()["code"], "INVALID_RESTOCK")

    def test_customer_detail_scopes_lookup_to_session_user(self):
        app.dependency_overrides[require_user] = lambda: SimpleNamespace(id=7, is_admin=False)
        with patch.object(order_service, "get_order", side_effect=order_service.OrderError(404, "Missing", "ORDER_NOT_FOUND")) as read:
            response = self.client.get("/api/v1/orders/DS-DEMO")
        self.assertEqual(response.status_code, 404)
        read.assert_called_once_with("DS-DEMO", 7)
