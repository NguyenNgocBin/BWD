from fastapi import APIRouter

from museum_api.core.http import add_http_route, redirect_to_trailing_slash
from . import controller


leaderboard_router = APIRouter(prefix="/api/v1/leaderboard", tags=["Bảng xếp hạng"])
add_http_route(leaderboard_router, "/", controller.get_leaderboard)
leaderboard_router.add_api_route(
    "", redirect_to_trailing_slash, methods=["GET", "HEAD", "OPTIONS"], include_in_schema=False,
)
