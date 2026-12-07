from datetime import datetime, timezone
from typing import Annotated

import jwt
from fastapi import BackgroundTasks, Depends, Request, Response
from pydantic import BaseModel, StringConstraints
from starlette.concurrency import run_in_threadpool
from starlette.responses import RedirectResponse

from . import audit, google, google_repository, password_hash, session_repository
from .account_token_repository import VERIFY_EMAIL
from .account_tokens import deliver_code
from .config import ACCESS_SECONDS, AUTH_PATH, GOOGLE_FLOW_SECONDS
from .identity import Identity, access_from_request, resolve_identity, verify_origin
from .rate_limit import consume_attempt
from .service import (
    AuthError,
    build_user_response,
    change_user_password,
    login_user,
    normalize_email,
    register_user,
    update_current_user_profile,
)
from .tokens import issue_access_token, read_access_token, signing_key


Email = Annotated[str, StringConstraints(min_length=1, max_length=255)]
Password = Annotated[str, StringConstraints(min_length=1, max_length=2048)]
GOOGLE_CALLBACK_PATH = f"{AUTH_PATH}/google/callback"


class LoginInput(BaseModel):
    email: Email
    password: Password
    remember: bool = True


class RegisterInput(BaseModel):
    username: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    email: Email
    password: Password


class ProfileInput(BaseModel):
    username: Annotated[str, StringConstraints(max_length=100)] | None = None
    email: Email | None = None
    avatar: Annotated[str, StringConstraints(max_length=255)] | None = None
    class_group: Annotated[str, StringConstraints(max_length=120)] | None = None
    current_password: Password | None = None


class PasswordInput(BaseModel):
    current_password: Password
    new_password: Password


class GoogleLoginInput(BaseModel):
    remember: bool = True


class GoogleLinkInput(BaseModel):
    password: Password


def require_origin(request: Request):
    verify_origin(request.headers, request.app.state.auth_settings)


def current_identity(request: Request):
    return resolve_identity(access_from_request(request.headers))


CurrentIdentity = Annotated[Identity, Depends(current_identity)]


def rate_limit(request, action, limit, window, *, actor=None):
    if actor is None:
        actor = request.client.host if request.client else "unknown"
    seconds = consume_attempt(action, actor, limit, window)
    if seconds:
        raise AuthError(
            "Bạn đã thử quá nhiều lần. Vui lòng thử lại sau.",
            429,
            "RATE_LIMITED",
            {"Retry-After": str(seconds)},
        )


def expire_legacy_cookies(response, settings):
    prefix = "__Host-" if settings.secure_cookies else ""
    for name in ("access", "refresh", "google"):
        response.delete_cookie(
            f"{prefix}dongson_{name}", secure=settings.secure_cookies, httponly=True, samesite="lax",
        )


def set_refresh_cookie(response, settings, session):
    remaining = max(0, int((session.expires_at - datetime.now(timezone.utc)).total_seconds()))
    response.set_cookie(
        settings.refresh_cookie,
        session.refresh_token,
        max_age=remaining if session.remember else None,
        path=AUTH_PATH,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
    )


def clear_session_cookies(response, settings):
    response.delete_cookie(
        settings.refresh_cookie, path=AUTH_PATH, httponly=True, secure=settings.secure_cookies, samesite="lax",
    )
    expire_legacy_cookies(response, settings)


def session_payload(user, session):
    remaining = int((session.expires_at - datetime.now(timezone.utc)).total_seconds())
    if remaining <= 0:
        raise AuthError("Phiên đăng nhập đã kết thúc.", 401, "SESSION_REVOKED")
    expires_in = min(ACCESS_SECONDS, remaining)
    return {
        "user": build_user_response(user),
        "access_token": issue_access_token(user.id, session.id, expires_in),
        "token_type": "Bearer",
        "expires_in": expires_in,
    }


def require_mailer(request):
    mailer = request.app.state.auth_mailer
    if mailer is None:
        raise AuthError("Gửi email xác thực chưa được cấu hình.", 503, "EMAIL_UNAVAILABLE")
    return mailer


def register(request: Request, payload: RegisterInput, background: BackgroundTasks):
    rate_limit(request, "register", 10, 3600)
    mailer = require_mailer(request)
    user = register_user(payload.username, payload.email, payload.password)
    background.add_task(
        deliver_code, mailer, request.app.state.auth_settings.web_origin, VERIFY_EMAIL, user.email, user_id=user.id,
    )
    return {"message": "Hãy kiểm tra email để xác minh tài khoản.", "user": build_user_response(user)}


def login(request: Request, response: Response, payload: LoginInput):
    rate_limit(request, "login", 20, 900)
    rate_limit(request, "login-account", 30, 900, actor=payload.email.strip().lower())
    try:
        user, session = login_user(payload.email, payload.password, payload.remember)
    except AuthError as error:
        audit.record("login_password", error.code or "rejected")
        raise
    settings = request.app.state.auth_settings
    session_repository.revoke_session(request.cookies.get(settings.refresh_cookie), None)
    expire_legacy_cookies(response, settings)
    set_refresh_cookie(response, settings, session)
    audit.record("login_password", "success", user.id)
    return session_payload(user, session)


def refresh(request: Request, response: Response):
    settings = request.app.state.auth_settings
    presented = request.cookies.get(settings.refresh_cookie)
    if not presented:
        raise AuthError("Phiên đăng nhập đã kết thúc.", 401, "SESSION_REVOKED")
    signing_key()
    try:
        session = session_repository.rotate_refresh(presented)
    except session_repository.RefreshConflict as error:
        raise AuthError("Phiên đang được làm mới ở tab khác.", 409, "REFRESH_CONFLICT") from error
    if not session:
        raise AuthError("Phiên đăng nhập đã kết thúc.", 401, "SESSION_REVOKED")
    user = session_repository.active_user(session.user_id, session.id)
    if not user:
        raise AuthError("Phiên đăng nhập đã kết thúc.", 401, "SESSION_REVOKED")
    set_refresh_cookie(response, settings, session)
    return session_payload(user, session)


def me(identity: CurrentIdentity):
    return {"user": build_user_response(identity.user)}


def logout(request: Request, response: Response):
    settings = request.app.state.auth_settings
    session_id = None
    token = access_from_request(request.headers)
    if token:
        try:
            _, session_id = read_access_token(token)
        except jwt.InvalidTokenError:
            pass
    session_repository.revoke_session(request.cookies.get(settings.refresh_cookie), session_id)
    audit.record("session_revoked", "logout")
    clear_session_cookies(response, settings)
    return {"message": "Đăng xuất thành công."}


def logout_all(request: Request, response: Response, identity: CurrentIdentity):
    session_repository.revoke_all_sessions(identity.user.id)
    audit.record("session_revoked", "logout_all", identity.user.id)
    clear_session_cookies(response, request.app.state.auth_settings)
    return {"message": "Đã đăng xuất khỏi tất cả thiết bị."}


def update_profile(request: Request, payload: ProfileInput, identity: CurrentIdentity, background: BackgroundTasks):
    previous_email = identity.user.email
    requested_email = normalize_email(payload.email) if payload.email is not None else previous_email
    mailer = require_mailer(request) if requested_email != previous_email else None
    user = update_current_user_profile(identity.user, **payload.model_dump(exclude_unset=True))
    if mailer and user.email == requested_email:
        background.add_task(
            deliver_code, mailer, request.app.state.auth_settings.web_origin, VERIFY_EMAIL, user.email, user_id=user.id,
        )
    return {"message": "Cập nhật thông tin thành công.", "user": build_user_response(user)}


def change_password(request: Request, response: Response, payload: PasswordInput, identity: CurrentIdentity):
    rate_limit(request, "change-password", 10, 900)
    result = change_user_password(identity.user, payload.current_password, payload.new_password)
    audit.record("session_revoked", "password_change", identity.user.id)
    clear_session_cookies(response, request.app.state.auth_settings)
    return result


def auth_options(request: Request):
    return {"google_enabled": request.app.state.google_client is not None}


async def _start_google(request, response, *, purpose, remember=False, session_id=None):
    settings = request.app.state.auth_settings
    client = request.app.state.google_client
    if not client:
        raise AuthError("Đăng nhập Google chưa được cấu hình.", 503, "GOOGLE_DISABLED")
    try:
        url, browser = await google.start_flow(client, settings, remember, purpose, session_id)
    except google.GoogleSignInError as error:
        raise AuthError("Tạm thời không thể kết nối với Google.", 502, "GOOGLE_UNAVAILABLE") from error
    response.set_cookie(
        settings.google_cookie,
        browser,
        max_age=GOOGLE_FLOW_SECONDS,
        path=GOOGLE_CALLBACK_PATH,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
    )
    return {"authorization_url": url}


async def google_login(request: Request, response: Response, payload: GoogleLoginInput):
    await run_in_threadpool(rate_limit, request, "google", 25, 900)
    return await _start_google(request, response, purpose="login", remember=payload.remember)


async def google_link(request: Request, response: Response, payload: GoogleLinkInput, identity: CurrentIdentity):
    await run_in_threadpool(rate_limit, request, "google-link", 10, 900)
    if not await run_in_threadpool(password_hash.check_password, payload.password, identity.user.password_hash):
        raise AuthError("Mật khẩu hiện tại không đúng.", 403, "INVALID_PASSWORD")
    return await _start_google(request, response, purpose="link", session_id=identity.session_id)


def google_unlink(request: Request, response: Response, payload: GoogleLinkInput, identity: CurrentIdentity):
    rate_limit(request, "google-unlink", 10, 900)
    user = identity.user
    if not user.password_hash:
        raise AuthError("Hãy thêm mật khẩu trước khi gỡ Google.", 403, "PASSWORD_REQUIRED")
    if not password_hash.check_password(payload.password, user.password_hash):
        raise AuthError("Mật khẩu hiện tại không đúng.", 403, "INVALID_PASSWORD")
    try:
        removed = google_repository.unlink_google_user(user.id, identity.session_id, user.password_hash)
    except google_repository.GoogleAccountConflict as error:
        raise AuthError("Phiên hoặc phương thức đăng nhập đã thay đổi.", 409, str(error)) from error
    if not removed:
        raise AuthError("Tài khoản chưa liên kết Google.", 409, "GOOGLE_NOT_LINKED")
    clear_session_cookies(response, request.app.state.auth_settings)
    audit.record("session_revoked", "google_unlinked", user.id)
    return {"message": "Đã gỡ Google. Hãy đăng nhập lại bằng mật khẩu."}


async def google_callback(request: Request):
    settings = request.app.state.auth_settings
    client = request.app.state.google_client
    params = request.query_params
    state = params.get("state", "")
    browser = request.cookies.get(settings.google_cookie, "")
    flow = None
    if client and len(state) == 43 and len(browser) == 43:
        flow = await run_in_threadpool(google_repository.consume_flow, state, browser)
    if not flow:
        return RedirectResponse(f"{settings.web_origin}/pages/login.html?google=google_invalid_state", status_code=303)

    target = "profile" if flow["purpose"] == "link" else "login"
    session = None
    status = "google_failed"
    code = params.get("code", "")
    if params.get("error") == "access_denied":
        status = "google_cancelled"
    elif 0 < len(code) <= 2048 and not params.get("error"):
        try:
            subject, email = await google.verified_account(client, settings.google_redirect_uri, code, flow)
            if flow["purpose"] == "link":
                if not email:
                    raise google.GoogleSignInError("google_unverified_email")
                await run_in_threadpool(
                    google_repository.link_google_user, subject, flow["link_user_id"], flow["link_session_id"],
                )
                status = "google_linked"
            else:
                signing_key()
                user = await run_in_threadpool(google_repository.get_or_create_google_user, subject, email)
                session = await run_in_threadpool(
                    session_repository.create_session, user, flow["remember"], google_subject=subject,
                )
                if session:
                    await run_in_threadpool(
                        session_repository.revoke_session, request.cookies.get(settings.refresh_cookie), None,
                    )
                    target, status = "profile", "google_ok"
                    audit.record("login_google", "success", user.id)
        except (google.GoogleSignInError, google_repository.GoogleAccountConflict) as error:
            status = str(error)
    if target == "login":
        audit.record("login_google", status)

    response = RedirectResponse(f"{settings.web_origin}/pages/{target}.html?google={status}", status_code=303)
    response.delete_cookie(
        settings.google_cookie, path=GOOGLE_CALLBACK_PATH, httponly=True, secure=settings.secure_cookies, samesite="lax",
    )
    if session:
        expire_legacy_cookies(response, settings)
        set_refresh_cookie(response, settings, session)
    return response
