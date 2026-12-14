import psycopg2.errors
from email_validator import EmailNotValidError, validate_email

from . import google_repository, password_hash, repository, session_repository
from .tokens import signing_key


class AuthError(Exception):
    def __init__(self, message, status_code=400, code=None, headers=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.headers = headers


def build_user_response(user):
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "avatar": user.avatar,
        "total_score": user.total_score,
        "class_group": user.class_group,
        "is_admin": user.is_admin,
        "has_password": user.password_hash is not None,
        "email_verified": user.email_verified_at is not None,
        "google_linked": google_repository.user_has_google(user.id),
    }


def normalize_email(email):
    try:
        normalized = validate_email(email.strip(), check_deliverability=False).normalized.lower()
    except EmailNotValidError as error:
        raise AuthError("Email không hợp lệ.") from error
    if len(normalized) > 255:
        raise AuthError("Email không hợp lệ.")
    return normalized


def normalize_username(username):
    username = username.strip()
    if not username or len(username) > 100:
        raise AuthError("Tên người dùng phải có từ 1 đến 100 ký tự.")
    return username


def validate_new_password(password):
    if not 15 <= len(password) <= 128:
        raise AuthError("Mật khẩu phải có từ 15 đến 128 ký tự.")


def register_user(username, email, password):
    username = normalize_username(username)
    email = normalize_email(email)
    validate_new_password(password)
    try:
        user = repository.create_user(username, email, password_hash.hash_password(password), verify_email=True)
    except psycopg2.errors.UniqueViolation as error:
        raise AuthError("Email hoặc tên người dùng đã tồn tại.", 409) from error
    return user


def login_user(email, password, remember):
    legacy_email = email.strip().lower()
    try:
        email = normalize_email(legacy_email)
    except AuthError:
        email = legacy_email
    user = repository.find_user_by_email(email)
    if not user and email != legacy_email:
        user = repository.find_user_by_email(legacy_email)
    if not password_hash.check_password(password, user.password_hash if user else None):
        raise AuthError("Email hoặc mật khẩu không chính xác.", 401, "INVALID_CREDENTIALS")
    if user.email_verification_required and not user.email_verified_at:
        raise AuthError("Hãy xác minh email trước khi đăng nhập.", 403, "EMAIL_VERIFICATION_REQUIRED")

    signing_key()
    upgrade = password_hash.needs_upgrade(user.password_hash, password)
    replacement = password_hash.hash_password(password) if upgrade else None
    session = session_repository.create_session(
        user, remember, password_login=True, upgraded_hash=replacement,
    )
    if not session:
        raise AuthError("Email hoặc mật khẩu không chính xác.", 401, "INVALID_CREDENTIALS")
    return user, session


def change_user_password(user, current_password, new_password):
    if user.password_hash is None:
        raise AuthError("Tài khoản này đăng nhập bằng Google.")
    validate_new_password(new_password)
    if not password_hash.check_password(current_password, user.password_hash):
        raise AuthError("Mật khẩu hiện tại không đúng.")
    if not repository.update_user_password(
        user.id, user.password_hash, password_hash.hash_password(new_password),
    ):
        raise AuthError("Mật khẩu đã thay đổi. Vui lòng đăng nhập lại.", 409)
    return {"message": "Đổi mật khẩu thành công. Vui lòng đăng nhập lại."}


def update_current_user_profile(user, username=None, email=None, avatar=None, class_group=None, current_password=None):
    if username is not None:
        username = normalize_username(username)

    if email is not None:
        email = normalize_email(email)
        if email == user.email:
            email = None
        elif not current_password or not password_hash.check_password(current_password, user.password_hash):
            raise AuthError("Xác nhận mật khẩu hiện tại để đổi email.", 403, "PASSWORD_REQUIRED")

    if avatar is not None:
        avatar = avatar.strip() or "default-avatar.png"

    update_group = class_group is not None
    if update_group:
        class_group = class_group.strip() or None

    try:
        updated_user = repository.update_user_profile(
            user.id, username=username, email=email, avatar=avatar, class_group=class_group,
            update_group=update_group, confirmed_hash=user.password_hash if email else None,
        )
    except psycopg2.errors.UniqueViolation as error:
        raise AuthError("Email hoặc tên người dùng đã tồn tại.", 409) from error

    if not updated_user:
        raise AuthError("Thông tin đăng nhập đã thay đổi. Vui lòng thử lại.", 409)
    return updated_user
