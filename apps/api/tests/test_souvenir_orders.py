import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from asgi import app
from museum_api.modules.auth.middleware import require_user
from museum_api.modules.orders import service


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
        with patch.object(service, "quote") as quote:
            response = self.client.post("/api/v1/orders/quote", json={
                "items": [{"product_id": 1, "quantity": 1}, {"product_id": 1, "quantity": 2}],
            })
        self.assertEqual(response.status_code, 422)
        quote.assert_not_called()

    def test_admin_cannot_submit_restock_while_confirming(self):
        app.dependency_overrides[require_user] = lambda: SimpleNamespace(id=1, is_admin=True)
        with patch.object(service.repository, "transaction") as transaction:
            response = self.client.patch("/api/v1/admin/orders/DS-DEMO/status", json={
                "status": "confirmed", "restock": {"1": 1},
            })
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["code"], "INVALID_RESTOCK")
        transaction.assert_not_called()

    def test_customer_detail_scopes_lookup_to_session_user(self):
        app.dependency_overrides[require_user] = lambda: SimpleNamespace(id=7, is_admin=False)
        with patch.object(service, "get_order", side_effect=service.OrderError(404, "Missing", "ORDER_NOT_FOUND")) as read:
            response = self.client.get("/api/v1/orders/DS-DEMO")
        self.assertEqual(response.status_code, 404)
        read.assert_called_once_with("DS-DEMO", 7)
