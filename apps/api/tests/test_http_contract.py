import unittest
from types import SimpleNamespace
from unittest import mock

from fastapi.testclient import TestClient

from asgi import create_asgi_app
from museum_api.modules.auth.config import AuthSettings
from museum_api.modules.auth.tokens import issue_access_token


ORIGIN = "http://localhost:5500"
GAME = "/api/v1/game-sessions"
LEADERBOARD = "/api/v1/leaderboard"
PROGRESSION = "/api/v1/progression/me"
CHAT = "/api/v1/chat"


class HttpContractTests(unittest.TestCase):
    def setUp(self):
        settings = AuthSettings(ORIGIN, "http://testserver", (ORIGIN,), False, "", "")
        self.client = self.enterContext(TestClient(create_asgi_app(settings), follow_redirects=False))

    def test_root_health_and_slash_redirects(self):
        self.assertEqual(self.client.get("/").text, "Server dang chay")
        self.assertEqual(self.client.get("/health").json(), {"status": "ok"})
        response = self.client.head("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"")
        for method, path in (("POST", GAME), ("GET", LEADERBOARD)):
            response = self.client.request(method, path + "?limit=3")
            self.assertEqual(response.status_code, 308)
            self.assertEqual(response.headers["location"], f"http://testserver{path}/?limit=3")
        self.assertEqual(self.client.get(GAME + "/me/").status_code, 404)
        self.assertEqual(self.client.post(CHAT + "/ask/").status_code, 404)
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 404)

    def test_openapi_contains_every_pre_migration_business_method(self):
        expected_methods = {
            "/api/v1/auth/register": "post",
            "/api/v1/auth/login": "post",
            "/api/v1/auth/me": "get",
            "/api/v1/auth/logout": "post",
            "/api/v1/auth/change-password": "put",
            "/api/v1/auth/profile": "put",
            f"{CHAT}/ask": "post",
            f"{CHAT}/feedback": "post",
            f"{CHAT}/status": "get",
            f"{GAME}/": "post",
            f"{GAME}/me": "get",
            PROGRESSION: "get",
            f"{LEADERBOARD}/": "get",
        }
        paths = self.client.get("/openapi.json").json()["paths"]
        for path, method in expected_methods.items():
            with self.subTest(path=path):
                self.assertIn(method, paths[path])
        self.assertNotIn(f"{LEADERBOARD}", paths)

    def test_bearer_errors_must_use_existing_envelope_and_cache_headers(self):
        for method, path in (("POST", GAME + "/"), ("GET", GAME + "/me"), ("GET", PROGRESSION)):
            missing = self.client.request(method, path)
            self.assertEqual(missing.status_code, 401)
            self.assertEqual(missing.json()["code"], "AUTH_REQUIRED")
            self.assertEqual(missing.headers["www-authenticate"], "Bearer")
            self.assertEqual(missing.headers["cache-control"], "no-store")
        response = self.client.get(LEADERBOARD + "/", headers={"Authorization": "wrong-scheme"})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "TOKEN_MALFORMED")

    def test_game_json_validation_keeps_service_messages(self):
        user = SimpleNamespace(id=1)
        headers = {"Content-Type": "application/json"}
        with mock.patch("museum_api.modules.auth.tokens.signing_key", return_value=b"x" * 32):
            headers["Authorization"] = "Bearer " + issue_access_token(user.id, "23213eba-227d-41d8-bff7-838c1be5bc43")
            with mock.patch("museum_api.modules.auth.identity.active_user", return_value=user):
                for body in ("{invalid", "null", "{}", '{"game_code":null}'):
                    response = self.client.post(GAME + "/", content=body, headers=headers)
                    self.assertEqual(response.status_code, 400)
                    self.assertEqual(response.json(), {"message": "game_code khong duoc de trong"})
                    self.assertEqual(response.headers["cache-control"], "private, no-store")
                with mock.patch(
                    "museum_api.modules.games.catalog_repository.find_game_by_code",
                    return_value=SimpleNamespace(is_active=True),
                ):
                    response = self.client.post(
                        GAME + "/", json={"game_code": "puzzle", "score": "invalid"}, headers=headers,
                    )
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json(), {"message": "score phai la so nguyen"})
                response = self.client.get(GAME + "/me?limit=invalid", headers=headers)
                self.assertEqual(response.status_code, 400)

    @mock.patch("museum_api.modules.leaderboard.service.get_leaderboard", return_value={"entries": []})
    def test_guest_leaderboard_keeps_first_query_value_and_private_cache(self, get_leaderboard):
        response = self.client.get(LEADERBOARD + "/?scope=puzzle&scope=tong&limit=5&period=week&group=G1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"entries": []})
        self.assertEqual(response.headers["cache-control"], "private, no-store")
        get_leaderboard.assert_called_once_with("puzzle", "5", None, "week", "G1")

    def test_chat_input_errors_preserve_request_id(self):
        headers = {"X-Request-ID": "migration-test", "Content-Type": "application/json"}
        for body, code in (
            ("{invalid", "empty_question"),
            ("null", "empty_question"),
            ('{"question": null}', "empty_question"),
            ('{"question": 123}', "invalid_question"),
            ('["invalid"]', "invalid_request"),
            ('{"question": "question", "history": true}', "invalid_history"),
        ):
            with self.subTest(body=body):
                response = self.client.post(CHAT + "/ask", content=body, headers=headers)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["error_code"], code)
                self.assertEqual(response.json()["request_id"], "migration-test")
                self.assertEqual(response.headers["x-request-id"], "migration-test")
        response = self.client.post(CHAT + "/feedback", json={"helpful": "true"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error_code"], "invalid_feedback")

    @mock.patch("museum_api.modules.chat.service.get_chat_status")
    def test_chat_status_and_unavailable_response(self, get_status):
        for ready, code in ((True, 200), (False, 503)):
            get_status.return_value = {"ready": ready}
            response = self.client.get(CHAT + "/status")
            self.assertEqual(response.status_code, code)
            self.assertIs(response.json()["ready"], ready)
            self.assertEqual(response.json()["request_id"], response.headers["x-request-id"])

    def test_frontend_preflight_and_origin_restrictions(self):
        headers = {
            "Origin": ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization, content-type",
        }
        response = self.client.options(GAME + "/", headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["access-control-allow-origin"], ORIGIN)
        self.assertEqual(response.headers["access-control-allow-credentials"], "true")
        self.assertEqual(self.client.options(GAME + "/", headers={**headers, "Origin": "https://other.example"}).status_code, 400)


if __name__ == "__main__":
    unittest.main()
