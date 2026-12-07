import hashlib
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt

from .config import ACCESS_SECONDS


ISSUER = "dongson-api"
AUDIENCE = "dongson-web"
ALGORITHM = "HS256"
_REFRESH_PATTERN = re.compile(r"[0-9a-f-]{36}\.[A-Za-z0-9_-]{43}")


def signing_key():
    key = os.getenv("JWT_SECRET", "").encode("utf-8")
    if len(key) < 32:
        raise RuntimeError("JWT_SECRET must contain at least 32 bytes.")
    return key


def issue_access_token(user_id, session_id, expires_in=ACCESS_SECONDS):
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "iss": os.getenv("JWT_ISSUER", ISSUER),
            "aud": os.getenv("JWT_AUDIENCE", AUDIENCE),
            "sub": str(user_id),
            "sid": str(session_id),
            "iat": now,
            "exp": now + timedelta(seconds=expires_in),
        },
        signing_key(),
        algorithm=ALGORITHM,
        headers={"typ": "at+jwt"},
    )


def read_access_token(token):
    if len(token) > 2048:
        raise jwt.InvalidTokenError("Access token too large")
    decoded = jwt.decode_complete(
        token,
        signing_key(),
        algorithms=[ALGORITHM],
        audience=os.getenv("JWT_AUDIENCE", AUDIENCE),
        issuer=os.getenv("JWT_ISSUER", ISSUER),
        options={"require": ["iss", "aud", "sub", "sid", "iat", "exp"]},
    )
    payload = decoded["payload"]
    if decoded["header"].get("typ") != "at+jwt":
        raise jwt.InvalidTokenError("Wrong token type")
    try:
        user_id = int(payload["sub"])
        session_id = str(UUID(payload["sid"]))
    except (ValueError, TypeError, AttributeError) as error:
        raise jwt.InvalidTokenError("Invalid session claims") from error
    if not 0 < user_id <= 2147483647:
        raise jwt.InvalidTokenError("Invalid account")
    return user_id, session_id


def token_hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_refresh_token(session_id):
    return f"{session_id}.{secrets.token_urlsafe(32)}"


def refresh_session_id(token):
    if not token or not _REFRESH_PATTERN.fullmatch(token):
        return None
    prefix = token.split(".", 1)[0]
    try:
        return str(UUID(prefix))
    except ValueError:
        return None
