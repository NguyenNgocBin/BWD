"""ASGI entry point for the Đông Sơn API."""

from dotenv import load_dotenv
from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

from museum_api.core.http import add_http_route
from museum_api.core.paths import API_ROOT
from museum_api.core.settings import load_settings
from museum_api.modules.auth.config import AUTH_PATH, load_auth_settings
from museum_api.modules.auth.controller import clear_session_cookies
from museum_api.modules.auth.google import create_client
from museum_api.modules.auth.routes import auth_router
from museum_api.modules.auth.service import AuthError
from museum_api.modules.auth.tokens import signing_key
from museum_api.modules.chat.routes import chat_router
from museum_api.modules.games.routes import game_session_router
from museum_api.modules.leaderboard.routes import leaderboard_router
from museum_api.modules.progression.routes import progression_router
from museum_api.modules.artifacts.routes import register_artifact_routes
from museum_api.modules.orders.routes import register_order_routes
from museum_api.modules.souvenirs import routes as souvenir_routes



load_dotenv(API_ROOT / ".env")

system_router = APIRouter(tags=["Vận hành"])


async def home():
    return HTMLResponse("Server dang chay")


async def health():
    return {"status": "ok"}


add_http_route(system_router, "/", home, response_class=HTMLResponse)
add_http_route(system_router, "/health", health)


def create_asgi_app(auth_settings=None, *, runtime_settings=None):
    """Register routes and dependencies without opening or modifying the database."""
    runtime_settings = runtime_settings or load_settings()
    settings = auth_settings or load_auth_settings()
    if auth_settings is None and runtime_settings.app_env == "production":
        signing_key()
    application = FastAPI(title="Đông Sơn API", debug=runtime_settings.debug, redirect_slashes=False)
    application.state.souvenir_shipping_fee_vnd = runtime_settings.souvenir_shipping_fee_vnd
    application.state.auth_settings = settings
    application.state.google_client = create_client(settings)

    @application.exception_handler(AuthError)
    async def auth_error(request: Request, error: AuthError):
        response = JSONResponse(
            {"message": error.message, "code": error.code},
            status_code=error.status_code,
            headers=error.headers,
        )
        if error.status_code == 401:
            response.headers.setdefault("WWW-Authenticate", "Bearer")
        if request.url.path == f"{AUTH_PATH}/refresh" and error.status_code == 401:
            clear_session_cookies(response, settings)
        return response

    @application.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError):
        return JSONResponse({"message": "Dữ liệu gửi lên không hợp lệ."}, status_code=422)

    @application.middleware("http")
    async def auth_response_headers(request, call_next):
        response = await call_next(request)
        if request.url.path.startswith(f"{AUTH_PATH}/"):
            response.headers["Cache-Control"] = "no-store"
            response.headers["Referrer-Policy"] = "no-referrer"
        return response

    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.allowed_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )
    application.include_router(auth_router)
    application.include_router(chat_router)
    application.include_router(game_session_router)
    application.include_router(leaderboard_router)
    application.include_router(progression_router)
    application.include_router(system_router)
    application.include_router(system_router)

    register_artifact_routes(application)
    register_order_routes(application)
    application.include_router(souvenir_routes.public_router)
    application.include_router(souvenir_routes.admin_router)
    return application


app = create_asgi_app()
