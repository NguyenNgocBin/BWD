from fastapi import APIRouter

from museum_api.core.http import add_http_route, redirect_to_trailing_slash
from . import controller


game_session_router = APIRouter(prefix="/api/v1/game-sessions", tags=["Lượt chơi"])
add_http_route(game_session_router, "/", controller.create_session, method="POST", status_code=201)
add_http_route(game_session_router, "/me", controller.get_my_sessions)
game_session_router.add_api_route(
    "", redirect_to_trailing_slash, methods=["POST", "OPTIONS"], include_in_schema=False,
)
