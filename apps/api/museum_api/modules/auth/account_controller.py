from typing import Annotated

from fastapi import BackgroundTasks, Request, Response
from pydantic import BaseModel, StringConstraints

from . import account_tokens, google_repository
from .account_token_repository import ENROLL_PASSWORD, RESET_PASSWORD, VERIFY_EMAIL
from .controller import CurrentIdentity, Email, Password, clear_session_cookies, rate_limit, require_mailer
from .service import AuthError


Code = Annotated[str, StringConstraints(min_length=1, max_length=128)]
FORGOT_MESSAGE = "Nếu tài khoản đủ điều kiện, bạn sẽ nhận được email đặt lại mật khẩu."
RESEND_MESSAGE = "Nếu địa chỉ cần xác minh, bạn sẽ nhận được email chứa mã."


class EmailInput(BaseModel):
    email: Email


class CodeInput(BaseModel):
    code: Code


class NewPasswordInput(CodeInput):
    new_password: Password


def schedule_public_email(request, background, email, purpose):
    mailer = request.app.state.auth_mailer
    if mailer:
        background.add_task(
            account_tokens.deliver_code, mailer, request.app.state.auth_settings.web_origin, purpose, email,
        )


def request_reset(request: Request, payload: EmailInput, background: BackgroundTasks):
    rate_limit(request, "request-reset", 12, 900)
    rate_limit(request, "request-reset-account", 4, 900, actor=payload.email.strip().lower())
    schedule_public_email(request, background, payload.email, RESET_PASSWORD)
    return {"message": FORGOT_MESSAGE}


def reset_password(request: Request, payload: NewPasswordInput):
    rate_limit(request, "complete-reset", 15, 900)
    account_tokens.complete(RESET_PASSWORD, payload.code, new_password=payload.new_password)
    # A different account may be logged in on this browser while a reset code is used.
    # The reset transaction revokes the owner's sessions. Leave unrelated cookies alone.
    return {"message": "Đã đặt lại mật khẩu. Bạn có thể đăng nhập với mật khẩu mới."}


def resend_verification(request: Request, payload: EmailInput, background: BackgroundTasks):
    rate_limit(request, "resend-email", 12, 900)
    rate_limit(request, "resend-email-account", 4, 900, actor=payload.email.strip().lower())
    schedule_public_email(request, background, payload.email, VERIFY_EMAIL)
    return {"message": RESEND_MESSAGE}


def verify_email(request: Request, payload: CodeInput):
    rate_limit(request, "verify-email", 15, 900)
    account_tokens.complete(VERIFY_EMAIL, payload.code)
    return {"message": "Email đã được xác minh."}


def start_password_setup(request: Request, identity: CurrentIdentity, background: BackgroundTasks):
    rate_limit(request, "password-setup-send", 10, 900)
    user = identity.user
    rate_limit(request, "password-setup-account", 4, 900, actor=str(user.id))
    if not user.email_verified_at or user.password_hash or not google_repository.user_has_google(user.id):
        raise AuthError("Cần đăng nhập bằng Google và xác minh email trước khi thêm mật khẩu.", 403, "PASSWORD_SETUP_NOT_ALLOWED")
    mailer = require_mailer(request)
    background.add_task(
        account_tokens.deliver_code, mailer, request.app.state.auth_settings.web_origin, ENROLL_PASSWORD,
        user.email, user_id=user.id, session_id=identity.session_id,
    )
    return {"message": "Hãy kiểm tra email đã xác minh để lấy mã thêm mật khẩu."}


def complete_password_setup(
    request: Request, response: Response, payload: NewPasswordInput, identity: CurrentIdentity,
):
    rate_limit(request, "password-setup-complete", 10, 900)
    account_tokens.complete(
        ENROLL_PASSWORD, payload.code, new_password=payload.new_password,
        user_id=identity.user.id, session_id=identity.session_id,
    )
    clear_session_cookies(response, request.app.state.auth_settings)
    return {"message": "Đã thêm mật khẩu. Vui lòng đăng nhập lại."}
