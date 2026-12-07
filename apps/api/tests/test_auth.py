import base64
import hashlib
import json
import os
import re
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qsl, parse_qs, quote, urlencode, urlsplit, urlunsplit
from uuid import uuid4
from unittest import mock

import bcrypt
import httpx2 as httpx
import jwt
import psycopg2
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from psycopg2 import sql

from asgi import create_asgi_app
from museum_api.infrastructure.database import connection as db
from museum_api.infrastructure.database.bootstrap import AUTH_SCHEMA_PATH, SCHEMA_PATH, initialize_database
from museum_api.modules.auth import tokens
from museum_api.modules.auth.config import AuthSettings
from museum_api.modules.auth.repository import create_user


WEB = "https://museum.example.org"
ORIGIN = {"Origin": WEB}
AUTH = "/api/v1/auth"
SETTINGS = AuthSettings(WEB, WEB, (WEB,), True, "client-test", "secret-test")
SIGNING_KEY = "test-only-signing-key-32-bytes-or-more"
PASSWORD = "A long synthetic password"
TEST_DATABASE = os.getenv("AUTH_TEST_DATABASE_URL")


class MailFixture:
    def __init__(self):
        self.messages = []

    def send(self, recipient, subject, body):
        self.messages.append((recipient, subject, body))

    def latest_code(self):
        return re.search(r"\n\n([A-Za-z0-9_-]{32})\n\n", self.messages[-1][2]).group(1)


class AuthBoundaryTests(unittest.TestCase):
    @mock.patch.dict(os.environ, {"JWT_SECRET": SIGNING_KEY})
    def test_access_requires_issuer_audience_type_and_expiry(self):
        session_id = str(uuid4())
        token = tokens.issue_access_token(42, session_id)
        self.assertEqual(tokens.read_access_token(token), (42, session_id))
        payload = jwt.decode(token, options={"verify_signature": False})
        for update in (
            {"aud": "other-app"},
            {"iss": "other-api"},
            {"sid": "bad-session-id"},
            {"exp": datetime.now(timezone.utc) - timedelta(seconds=1)},
        ):
            invalid = jwt.encode({**payload, **update}, SIGNING_KEY, algorithm="HS256", headers={"typ": "at+jwt"})
            with self.assertRaises(jwt.InvalidTokenError):
                tokens.read_access_token(invalid)
        with self.assertRaises(jwt.InvalidTokenError):
            tokens.read_access_token(jwt.encode(payload, SIGNING_KEY, algorithm="HS256"))

    def test_asgi_rejects_other_origin_and_does_not_echo_password_errors(self):
        with TestClient(create_asgi_app(SETTINGS), base_url=WEB) as client:
            login = {"email": "bad", "password": "x" * 2049}
            response = client.post(AUTH + "/login", headers={"Origin": "https://other.example.org"}, json=login)
            self.assertEqual(response.status_code, 403)
            response = client.post(AUTH + "/login", headers=ORIGIN, json=login)
            self.assertEqual(response.status_code, 422)
            self.assertNotIn(login["password"], response.text)
            self.assertEqual(client.get("/health").json(), {"status": "ok"})


@unittest.skipUnless(TEST_DATABASE, "Set AUTH_TEST_DATABASE_URL to a PostgreSQL test database.")
class AuthPostgresTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = "auth_test_" + uuid4().hex
        with psycopg2.connect(TEST_DATABASE) as connection, connection.cursor() as cursor:
            cursor.execute(sql.SQL("create schema {}").format(sql.Identifier(cls.schema)))
        cls.addClassCleanup(cls._remove_schema)
        cls._old_pool = db._connection_pool
        db._connection_pool = None
        cls.addClassCleanup(cls._restore_pool)
        database_url = urlsplit(TEST_DATABASE)
        parameters = dict(parse_qsl(database_url.query))
        parameters["options"] = f"-c search_path={cls.schema}"
        schema_url = urlunsplit(database_url._replace(query=urlencode(parameters, quote_via=quote)))
        patch = mock.patch.dict(os.environ, {
            "JWT_SECRET": SIGNING_KEY,
            "DATABASE_URL": schema_url,
        })
        patch.start()
        cls.addClassCleanup(patch.stop)
        db.execute(SCHEMA_PATH.read_text(encoding="utf-8"))
        cls.legacy_email = "legacy-" + uuid4().hex[:12] + "@example.org"
        password_hash = bcrypt.hashpw(b"old-pass", bcrypt.gensalt()).decode()
        cls.legacy_user = db.execute(
            "insert into users (username, email, password_hash, total_score) values (%s, %s, %s, 55) returning id",
            ("legacy-" + uuid4().hex[:12], cls.legacy_email, password_hash),
            fetch_one_result=True,
        )["id"]
        db.execute(
            "insert into game_sessions (user_id, game_id, score) select %s, id, 55 from games where code = 'puzzle'",
            (cls.legacy_user,),
        )
        db.execute(
            """
            insert into user_game_stats (user_id, game_id, best_score, total_score, play_count)
            select %s, id, 55, 55, 1 from games where code = 'puzzle'
            """,
            (cls.legacy_user,),
        )
        db.execute(
            """
            create table auth_google_accounts (
                google_sub varchar(255) primary key,
                user_id integer not null unique references users(id) on delete cascade
            )
            """,
        )
        db.execute(
            "insert into auth_google_accounts (google_sub, user_id) values ('legacy-google-identity', %s)",
            (cls.legacy_user,),
        )
        initialize_database(AUTH_SCHEMA_PATH)

    @classmethod
    def _restore_pool(cls):
        if db._connection_pool:
            db._connection_pool.closeall()
        db._connection_pool = cls._old_pool

    @classmethod
    def _remove_schema(cls):
        with psycopg2.connect(TEST_DATABASE) as connection, connection.cursor() as cursor:
            cursor.execute(sql.SQL("drop schema {} cascade").format(sql.Identifier(cls.schema)))

    def setUp(self):
        db.execute("truncate auth_rate_windows")
        self.mailer = MailFixture()
        self.app = create_asgi_app(SETTINGS, mailer=self.mailer)
        self.client = self.enterContext(TestClient(self.app, base_url=WEB))
        # Prefix a generated username so repeated runs never share test accounts.
        self.name = uuid4().hex[:12]
        self.email = self.name + "@example.org"

    def register(self, verify=True):
        response = self.client.post(AUTH + "/register", headers=ORIGIN, json={
            "username": self.name, "email": self.email, "password": PASSWORD,
        })
        self.assertEqual(response.status_code, 201, response.text)
        if verify:
            self.assertEqual(self.client.post(AUTH + "/email/verify", headers=ORIGIN, json={
                "code": self.mailer.latest_code(),
            }).status_code, 200)
        return response.json()["user"]

    def login(self, client=None, password=PASSWORD, remember=True):
        client = client or self.client
        response = client.post(AUTH + "/login", headers=ORIGIN, json={
            "email": self.email, "password": password, "remember": remember,
        })
        self.assertEqual(response.status_code, 200, response.text)
        access = response.json()["access_token"]
        client.headers["Authorization"] = "Bearer " + access
        header = next(item for item in response.headers.get_list("set-cookie") if item.startswith(SETTINGS.refresh_cookie + "="))
        self.assertIn("HttpOnly", header)
        self.assertIn("Secure", header)
        self.assertIn("Path=" + AUTH, header)
        self.assertEqual("Max-Age=" in header, remember)
        self.assertNotIn(access, str(response.headers))
        return response

    def restore(self, client=None):
        client = client or self.client
        response = client.post(AUTH + "/refresh", headers=ORIGIN)
        self.assertEqual(response.status_code, 200, response.text)
        client.headers["Authorization"] = "Bearer " + response.json()["access_token"]
        return response

    def test_legacy_api_and_session_revocation(self):
        self.email = self.legacy_email
        self.login(password="old-pass")
        self.assertTrue(db.fetch_one("select password_hash from users where id = %s", (self.legacy_user,))["password_hash"].startswith("$argon2id$"))
        profile = self.client.get(AUTH + "/me").json()["user"]
        self.assertEqual(profile["id"], self.legacy_user)
        self.assertEqual(profile["total_score"], 55)
        self.assertFalse(profile["email_verified"])
        self.assertEqual(db.fetch_one("select user_id from auth_identities where provider = 'google' and subject = 'legacy-google-identity'")["user_id"], self.legacy_user)
        previous = self.client.get("/api/v1/game-sessions/me").json()["sessions"]
        self.assertEqual([session["score"] for session in previous], [55])
        self.assertEqual(self.client.post("/api/v1/game-sessions/", headers={"Authorization": ""}, json={}).status_code, 401)
        another = create_user("other-" + self.name, self.name + "@example.org", "fixture-hash")
        result = self.client.post("/api/v1/game-sessions/", headers=ORIGIN, json={
            "game_code": "puzzle", "score": 80, "level_reached": 1,
            "metadata": {"completed_levels": [1]}, "user_id": another.id,
        })
        self.assertEqual(result.status_code, 201, result.text)
        self.assertEqual(result.json()["session"]["user_id"], self.legacy_user)
        self.assertEqual(result.json()["user_total_score"], 80)
        self.assertFalse(db.fetch_one("select 1 from game_sessions where user_id = %s", (another.id,)))
        self.assertEqual(
            db.fetch_one("select score from game_sessions where id = %s", (result.json()["session"]["id"],))["score"],
            80,
        )
        self.assertEqual(db.fetch_one("select total_score from users where id = %s", (self.legacy_user,))["total_score"], 80)
        progression = self.client.get("/api/v1/progression/me")
        self.assertEqual(progression.status_code, 200)
        self.assertEqual(progression.json()["achievements"], result.json()["progression"]["achievements"])
        self.assertTrue(next(
            mission["completed"] for mission in progression.json()["daily_missions"]
            if mission["code"] == "complete_puzzle_level"
        ))
        leaderboard = self.client.get("/api/v1/leaderboard/?scope=puzzle")
        self.assertEqual(leaderboard.status_code, 200)
        self.assertEqual(leaderboard.json()["current_user"]["selected_score"], 80)
        self.assertEqual(self.client.get(
            "/api/v1/leaderboard/?scope=puzzle", headers={"Authorization": ""}
        ).status_code, 401)
        bearer = {"Authorization": self.client.headers["Authorization"]}
        self.assertEqual(self.client.post(AUTH + "/logout", headers=ORIGIN).status_code, 200)
        self.assertEqual(self.client.get(AUTH + "/me", headers=bearer).json()["code"], "SESSION_REVOKED")
        self.assertEqual(self.client.get("/api/v1/game-sessions/me", headers=bearer).status_code, 401)

    def test_refresh_only_one_consumer_and_replay_revokes_the_session(self):
        self.register()
        self.login(remember=False)
        old_refresh = self.client.cookies.get(SETTINGS.refresh_cookie)
        expiry = db.fetch_one(
            "select expires_at, expires_at - now() as remaining from auth_sessions where id = %s",
            (tokens.refresh_session_id(old_refresh),),
        )
        self.assertTrue(timedelta(hours=11, minutes=59) <= expiry["remaining"] <= timedelta(hours=12))
        self.client.headers.pop("Authorization")
        self.assertEqual(self.client.get(AUTH + "/me").status_code, 401)
        cloned = self.enterContext(TestClient(self.app, base_url=WEB))
        cloned.cookies.set(SETTINGS.refresh_cookie, old_refresh, domain="museum.example.org", path=AUTH)
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda client: client.post(AUTH + "/refresh", headers=ORIGIN), [self.client, cloned]))
        self.assertCountEqual([item.status_code for item in responses], [200, 409])
        winner, conflict = sorted(responses, key=lambda item: item.status_code)
        self.assertNotIn("set-cookie", conflict.headers)
        self.assertEqual(conflict.json()["code"], "REFRESH_CONFLICT")
        self.assertEqual(db.fetch_one("select expires_at from auth_sessions where id = %s", (tokens.refresh_session_id(old_refresh),))["expires_at"], expiry["expires_at"])
        db.execute("update auth_spent_refresh_tokens set used_at = now() - interval '10 seconds' where token_hash = %s", (tokens.token_hash(old_refresh),))
        replay = self.enterContext(TestClient(self.app, base_url=WEB))
        replay.cookies.set(SETTINGS.refresh_cookie, old_refresh)
        self.assertEqual(replay.post(AUTH + "/refresh", headers=ORIGIN).status_code, 401)
        self.assertEqual(self.client.get(AUTH + "/me", headers={"Authorization": "Bearer " + winner.json()["access_token"]}).status_code, 401)

    def test_password_change_and_logout_all_revoke_other_devices(self):
        self.register()
        device = self.enterContext(TestClient(self.app, base_url=WEB))
        self.login()
        self.login(device)
        self.assertEqual(self.client.post(AUTH + "/logout", headers=ORIGIN).status_code, 200)
        self.assertEqual(self.client.get(AUTH + "/me").status_code, 401)
        self.assertEqual(device.get(AUTH + "/me").status_code, 200)
        self.login()
        self.assertEqual(self.client.post(AUTH + "/logout-all", headers=ORIGIN).status_code, 200)
        self.assertEqual(device.get(AUTH + "/me").status_code, 401)
        self.login()
        self.login(device)
        response = self.client.put(AUTH + "/change-password", headers=ORIGIN, json={
            "current_password": PASSWORD, "new_password": "A different long synthetic password",
        })
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(device.get(AUTH + "/me").status_code, 401)
        self.login(password="A different long synthetic password")

    def test_rejects_bad_and_stateless_jwts_in_auth_and_game_routers(self):
        self.register()
        access = self.login().json()["access_token"]
        payload = jwt.decode(access, options={"verify_signature": False})
        invalid = [
            jwt.encode(payload, "different-test-signing-key-long-enough", algorithm="HS256", headers={"typ": "at+jwt"}),
            jwt.encode({**payload, "aud": "wrong"}, SIGNING_KEY, algorithm="HS256", headers={"typ": "at+jwt"}),
            jwt.encode({**payload, "exp": datetime.now(timezone.utc) - timedelta(seconds=1)}, SIGNING_KEY, algorithm="HS256", headers={"typ": "at+jwt"}),
            jwt.encode({"user_id": int(payload["sub"]), "exp": payload["exp"]}, SIGNING_KEY, algorithm="HS256"),
        ]
        for token in invalid:
            for path in (AUTH + "/me", "/api/v1/game-sessions/me"):
                self.assertEqual(self.client.get(path, headers={"Authorization": "Bearer " + token}).status_code, 401)

    def test_google_requires_browser_binding_and_links_existing_account_explicitly(self):
        local_user = self.register()
        provider = self.app.state.google_client
        self.assertIsNotNone(provider)
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        public_jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
        public_jwk["kid"] = "fixture"
        claims = {"sub": "google-fixture", "email": self.email}
        flow = {}

        def provider_response(request):
            if request.url.path.endswith("openid-configuration"):
                return httpx.Response(200, json={
                    "issuer": "https://accounts.google.com",
                    "authorization_endpoint": "https://accounts.google.com/o/oauth2/v2/auth",
                    "token_endpoint": "https://oauth2.googleapis.com/token",
                    "jwks_uri": "https://www.googleapis.com/oauth2/v3/certs",
                    "id_token_signing_alg_values_supported": ["RS256"],
                })
            if request.url.path.endswith("/certs"):
                return httpx.Response(200, json={"keys": [public_jwk]})
            self.assertEqual(request.url.path, "/token")
            verifier = parse_qs(request.content.decode())["code_verifier"][0]
            challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
            self.assertEqual(challenge, flow["code_challenge"][0])
            now = datetime.now(timezone.utc)
            token = jwt.encode({
                "iss": "https://accounts.google.com", "aud": SETTINGS.google_client_id,
                "iat": now, "exp": now + timedelta(minutes=5), "email_verified": True,
                "nonce": flow["nonce"][0],
                **claims,
            }, key, algorithm="RS256", headers={"kid": "fixture"})
            return httpx.Response(200, json={"id_token": token, "access_token": "provider-test-access", "token_type": "Bearer"})

        provider.client_kwargs["transport"] = httpx.MockTransport(provider_response)

        def start(path, payload=None):
            response = self.client.post(AUTH + path, headers=ORIGIN, json=payload or {})
            self.assertEqual(response.status_code, 200, response.text)
            flow.clear()
            flow.update(parse_qs(urlsplit(response.json()["authorization_url"]).query))
            self.assertEqual(flow["code_challenge_method"], ["S256"])
            return AUTH + "/google/callback?code=fixture&state=" + flow["state"][0]

        callback = start("/google/start")
        unbound = self.enterContext(TestClient(self.app, base_url=WEB))
        self.assertIn("google_invalid_state", unbound.get(callback, follow_redirects=False).headers["location"])
        self.assertIn("google_existing_email", self.client.get(callback, follow_redirects=False).headers["location"])
        self.assertIn("google_invalid_state", self.client.get(callback, follow_redirects=False).headers["location"])

        callback = start("/google/start")
        claims["nonce"] = "wrong-nonce"
        self.assertIn("google_failed", self.client.get(callback, follow_redirects=False).headers["location"])
        del claims["nonce"]

        self.login()
        callback = start("/google/link", {"password": PASSWORD})
        self.assertIn("google_linked", self.client.get(callback, follow_redirects=False).headers["location"])
        self.assertTrue(self.client.get(AUTH + "/me").json()["user"]["google_linked"])
        self.client.post(AUTH + "/logout", headers=ORIGIN)
        claims.update(email="changed-" + self.email)
        callback = start("/google/start")
        self.assertIn("google_ok", self.client.get(callback, follow_redirects=False).headers["location"])
        self.restore()
        self.assertEqual(self.client.get(AUTH + "/me").json()["user"]["id"], local_user["id"])
        self.assertEqual(self.client.get(AUTH + "/me").json()["user"]["email"], self.email)
        self.assertEqual(self.client.post(AUTH + "/google/unlink", headers=ORIGIN, json={"password": "wrong"}).status_code, 403)
        self.assertEqual(self.client.post(AUTH + "/google/unlink", headers=ORIGIN, json={"password": PASSWORD}).status_code, 200)
        self.assertEqual(self.client.get(AUTH + "/me").status_code, 401)
        self.assertFalse(self.login().json()["user"]["google_linked"])

        self.client.post(AUTH + "/logout", headers=ORIGIN)
        claims.update(sub="google-new-account", email="new-" + self.email)
        callback = start("/google/start")
        self.assertIn("google_ok", self.client.get(callback, follow_redirects=False).headers["location"])
        self.restore()
        new_user = self.client.get(AUTH + "/me").json()["user"]
        self.assertNotEqual(new_user["id"], local_user["id"])
        self.assertFalse(new_user["has_password"])
        self.assertEqual(self.client.post(AUTH + "/google/unlink", headers=ORIGIN, json={"password": PASSWORD}).status_code, 403)

        callback = start("/google/start")
        self.assertIn("google_cancelled", self.client.get(callback.replace("code=fixture", "error=access_denied"), follow_redirects=False).headers["location"])
        callback = start("/google/start")
        state = parse_qs(urlsplit(callback).query)["state"][0]
        db.execute("update auth_google_flows set expires_at = now() - interval '1 second' where state_hash = %s", (tokens.token_hash(state),))
        self.assertIn("google_invalid_state", self.client.get(callback, follow_redirects=False).headers["location"])

    def test_two_google_link_callbacks_cannot_claim_the_same_identity(self):
        self.register()
        self.login()
        other = self.enterContext(TestClient(self.app, base_url=WEB))
        self.name = uuid4().hex[:12]
        self.email = self.name + "@example.org"
        self.register()
        self.login(other)

        async def fake_authorize(client, redirect_uri, state, verifier, nonce):
            return "https://accounts.google.com/o/oauth2/v2/auth?state=" + state

        with mock.patch("museum_api.modules.auth.google.authorization_url", side_effect=fake_authorize), mock.patch(
            "museum_api.modules.auth.google.verified_account", return_value=("shared-google-sub", "verified@example.org"),
        ):
            callbacks = []
            for client in (self.client, other):
                started = client.post(AUTH + "/google/link", headers=ORIGIN, json={"password": PASSWORD})
                self.assertEqual(started.status_code, 200, started.text)
                state = parse_qs(urlsplit(started.json()["authorization_url"]).query)["state"][0]
                callbacks.append((client, AUTH + "/google/callback?code=fixture&state=" + state))
            with ThreadPoolExecutor(max_workers=2) as pool:
                response_urls = list(pool.map(lambda args: args[0].get(args[1], follow_redirects=False).headers["location"], callbacks))
        self.assertCountEqual([parse_qs(urlsplit(url).query)["google"][0] for url in response_urls], ["google_linked", "google_already_linked"])
        self.assertEqual(db.fetch_one("select count(*) from auth_identities where provider = 'google' and subject = %s", ("shared-google-sub",))["count"], 1)

    def test_signup_verification_and_reset_tokens_are_single_use_and_expire(self):
        user = self.register(verify=False)
        verification = self.mailer.latest_code()
        self.assertFalse(user["email_verified"])
        self.assertNotIn(verification, self.mailer.messages[-1][2].split("Mở ")[1])
        self.assertEqual(self.client.post(AUTH + "/login", headers=ORIGIN, json={
            "email": self.email, "password": PASSWORD,
        }).json()["code"], "EMAIL_VERIFICATION_REQUIRED")

        def reset(code):
            return self.client.post(AUTH + "/password/reset", headers=ORIGIN, json={
                "code": code, "new_password": "changed account password",
            })

        self.assertEqual(reset(verification).status_code, 400)
        self.assertEqual(self.client.post(AUTH + "/email/verify", headers=ORIGIN, json={"code": verification}).status_code, 200)
        self.assertEqual(self.client.post(AUTH + "/email/verify", headers=ORIGIN, json={"code": verification}).status_code, 400)
        self.login()
        device = self.enterContext(TestClient(self.app, base_url=WEB))
        self.login(device)
        self.assertTrue(self.client.get(AUTH + "/me").json()["user"]["email_verified"])
        def forgot(email):
            return self.client.post(AUTH + "/password/forgot", headers=ORIGIN, json={"email": email})

        self.assertEqual(forgot(self.email).json(), forgot("unknown@example.org").json())
        self.assertEqual(len(self.mailer.messages), 2)
        expired = self.mailer.latest_code()
        stored = db.fetch_one("select token_hash from auth_account_tokens where purpose = 'reset_password' and user_id = %s", (user["id"],))
        self.assertEqual(stored["token_hash"], tokens.token_hash(expired))
        db.execute("update auth_account_tokens set expires_at = now() - interval '1 second' where token_hash = %s", (tokens.token_hash(expired),))
        self.assertEqual(reset(expired).status_code, 400)
        forgot(self.email)
        code = self.mailer.latest_code()
        self.assertEqual(self.client.post(AUTH + "/password/reset", headers={"Origin": "https://bad.example.org"}, json={
            "code": code, "new_password": "changed account password",
        }).status_code, 403)
        with self.assertLogs("uvicorn.error.auth", "INFO") as logs:
            self.assertEqual(reset(code).status_code, 200)
        self.assertIn("session_revoked", " ".join(logs.output))
        self.assertNotIn(code, " ".join(logs.output))
        self.assertNotIn("changed account password", " ".join(logs.output))
        self.assertEqual(reset(code).status_code, 400)
        for client in (self.client, device):
            for path in (AUTH + "/me", "/api/v1/game-sessions/me"):
                self.assertEqual(client.get(path).status_code, 401)
        self.login(password="changed account password")

    def test_google_only_password_setup_requires_verified_email_code_and_same_session(self):
        from museum_api.modules.auth.google_repository import get_or_create_google_user
        from museum_api.modules.auth.session_repository import create_session

        google_sub = "google-only-setup"
        user = get_or_create_google_user(google_sub, self.email)
        self.assertIsNotNone(user.email_verified_at)
        other = self.enterContext(TestClient(self.app, base_url=WEB))
        for client in (self.client, other):
            session = create_session(user, True, google_subject=google_sub)
            client.headers["Authorization"] = "Bearer " + tokens.issue_access_token(user.id, session.id)
        started = self.client.post(AUTH + "/password/setup/start", headers=ORIGIN)
        self.assertEqual(started.status_code, 200, started.text)
        code = self.mailer.latest_code()
        payload = {"code": code, "new_password": PASSWORD}
        self.assertEqual(other.post(AUTH + "/password/setup", headers=ORIGIN, json=payload).status_code, 400)
        self.assertEqual(self.client.post(AUTH + "/password/setup", headers=ORIGIN, json=payload).status_code, 200)
        self.assertEqual(other.get(AUTH + "/me").status_code, 401)
        self.assertEqual(self.login().json()["user"]["id"], user.id)
        self.assertEqual(self.client.post(AUTH + "/password/setup", headers=ORIGIN, json=payload).status_code, 400)

    def test_verification_resend_rate_limit_does_not_depend_on_account_existence(self):
        self.register(verify=False)
        for address in (self.email, "unknown@example.org"):
            for _ in range(4):
                response = self.client.post(AUTH + "/email/resend", headers=ORIGIN, json={"email": address})
                self.assertEqual(response.status_code, 200)
            refused = self.client.post(AUTH + "/email/resend", headers=ORIGIN, json={"email": address})
            self.assertEqual(refused.status_code, 429)
            self.assertGreater(int(refused.headers["retry-after"]), 0)

    def test_bcrypt_boundary_keeps_the_legacy_hash(self):
        prefix = "a" * 72
        digest = bcrypt.hashpw(prefix.encode(), bcrypt.gensalt()).decode()
        user = create_user(self.name, self.email, digest)
        self.login(password=prefix + "-legacy-suffix")
        self.assertEqual(db.fetch_one("select password_hash from users where id = %s", (user.id,))["password_hash"], digest)
