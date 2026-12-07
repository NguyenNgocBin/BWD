from dataclasses import dataclass

import jwt

from .repository import User
from .service import AuthError
from .session_repository import active_user
from .tokens import read_access_token


@dataclass(frozen=True)
class Identity:
    user: User
    session_id: str


def access_from_request(headers):
    header = headers.get("Authorization")
    if header is None:
        return None
    parts = header.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise AuthError("Token cần có định dạng Bearer.", 401, "TOKEN_MALFORMED")
    return parts[1]


def resolve_identity(token):
    if not token:
        raise AuthError("Vui lòng đăng nhập.", 401, "AUTH_REQUIRED")
    try:
        user_id, session_id = read_access_token(token)
    except jwt.ExpiredSignatureError as error:
        raise AuthError("Token truy cập đã hết hạn.", 401, "TOKEN_EXPIRED") from error
    except jwt.InvalidTokenError as error:
        raise AuthError("Token truy cập không hợp lệ.", 401, "TOKEN_INVALID") from error
    user = active_user(user_id, session_id)
    if not user:
        raise AuthError("Phiên đăng nhập đã kết thúc.", 401, "SESSION_REVOKED")
    return Identity(user, session_id)


def verify_origin(headers, settings):
    if headers.get("Origin") not in settings.allowed_origins:
        raise AuthError("Nguồn yêu cầu không được phép.", 403, "ORIGIN_NOT_ALLOWED")
