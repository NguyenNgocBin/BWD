import os
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from museum_api.core.settings import load_settings


AUTH_PATH = "/api/v1/auth"
ACCESS_SECONDS = 10 * 60
GOOGLE_FLOW_SECONDS = 5 * 60


def _origin(value):
    parsed = urlsplit(value.strip().rstrip("/"))
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.path
        or parsed.query
        or parsed.fragment
        or "*" in parsed.netloc
    ):
        raise RuntimeError("Auth requires exact HTTP(S) origins.")
    return f"{parsed.scheme}://{parsed.netloc}"


@dataclass(frozen=True)
class AuthSettings:
    web_origin: str
    public_origin: str
    allowed_origins: tuple[str, ...]
    secure_cookies: bool
    google_client_id: str
    google_client_secret: str = field(repr=False)

    @property
    def refresh_cookie(self):
        return "__Secure-dongson_refresh" if self.secure_cookies else "dongson_refresh_v2"

    @property
    def google_cookie(self):
        return "__Secure-dongson_google" if self.secure_cookies else "dongson_google_v2"

    @property
    def google_enabled(self):
        return bool(self.google_client_id and self.google_client_secret)

    @property
    def google_redirect_uri(self):
        return f"{self.public_origin}{AUTH_PATH}/google/callback"


def load_auth_settings():
    settings = load_settings()
    web_origin = _origin(os.getenv("WEB_ORIGIN", "http://localhost:5500"))
    public_origin = _origin(os.getenv("API_PUBLIC_ORIGIN", "http://localhost:5000"))
    extra_origins = () if settings.cors_origins == "*" else settings.cors_origins
    allowed_origins = tuple(dict.fromkeys([web_origin, *map(_origin, extra_origins)]))
    secure_cookies = public_origin.startswith("https://")
    if settings.app_env == "production" and (
        not secure_cookies or public_origin != web_origin
        or any(not origin.startswith("https://") for origin in allowed_origins)
    ):
        raise RuntimeError("Production requires the same HTTPS WEB_ORIGIN and API_PUBLIC_ORIGIN and HTTPS CORS origins.")
    return AuthSettings(
        web_origin=web_origin,
        public_origin=public_origin,
        allowed_origins=allowed_origins,
        secure_cookies=secure_cookies,
        google_client_id=os.getenv("GOOGLE_CLIENT_ID", "").strip(),
        google_client_secret=os.getenv("GOOGLE_CLIENT_SECRET", "").strip(),
    )
