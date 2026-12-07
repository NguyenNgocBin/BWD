import re
import secrets

from . import account_token_repository as challenges
from . import audit, password_hash, repository
from .service import AuthError, normalize_email, validate_new_password
from .tokens import token_hash


_TOKEN_FORMAT = re.compile(r"[A-Za-z0-9_-]{32}")
_EMAILS = {
    challenges.VERIFY_EMAIL: ("Xác minh email Đông Sơn", "xác minh email", "verify", 24 * 60 * 60),
    challenges.RESET_PASSWORD: ("Đặt lại mật khẩu Đông Sơn", "đặt lại mật khẩu", "reset", 30 * 60),
    challenges.ENROLL_PASSWORD: ("Thêm mật khẩu Đông Sơn", "thêm mật khẩu", None, 15 * 60),
}
INVALID_CODE = "Mã không hợp lệ, đã hết hạn hoặc đã được sử dụng."


def deliver_code(mailer, web_origin, purpose, email, *, user_id=None, session_id=None):
    try:
        if user_id is None:
            try:
                email = normalize_email(email)
            except AuthError:
                return
            user = repository.find_user_by_email(email)
            if not user:
                return
            user_id = user.id

        subject, action, page, expires = _EMAILS[purpose]
        raw = secrets.token_urlsafe(24)
        recipient = challenges.issue(user_id, purpose, token_hash(raw), expires, email, session_id)
        if recipient is None:
            return
        destination = f"{web_origin}/pages/login.html?auth={page}" if page else f"{web_origin}/pages/profile.html"
        text = (
            f"Mã để {action}:\n\n{raw}\n\n"
            f"Mở {destination} và nhập mã. Mã có hiệu lực trong {expires // 60} phút.\n"
            "Nếu bạn không yêu cầu thao tác này, hãy bỏ qua email."
        )
        mailer.send(recipient, subject, text)
        audit.record("auth_email_" + purpose, "sent", user_id)
    except Exception:
        # SMTP errors may contain a recipient or the message. Keep them out of auth logs.
        audit.record("auth_email_" + purpose, "delivery_failed", user_id)


def complete(purpose, raw, *, new_password=None, user_id=None, session_id=None):
    code = raw.strip()
    if not _TOKEN_FORMAT.fullmatch(code):
        raise AuthError(INVALID_CODE, 400, "INVALID_ACCOUNT_CODE")
    new_hash = None
    if new_password is not None:
        validate_new_password(new_password)
        new_hash = password_hash.hash_password(new_password)
    owner_id = challenges.consume(
        purpose, token_hash(code), user_id=user_id, session_id=session_id, new_hash=new_hash,
    )
    if owner_id is None:
        audit.record("account_" + purpose, "rejected")
        raise AuthError(INVALID_CODE, 400, "INVALID_ACCOUNT_CODE")
    audit.record("account_" + purpose, "success", owner_id)
    if new_hash:
        audit.record("session_revoked", purpose, owner_id)
    return owner_id
