from fastapi import APIRouter

from museum_api.core.http import add_http_route
from . import controller


progression_router = APIRouter(prefix="/api/v1/progression", tags=["Tiến độ"])
add_http_route(progression_router, "/me", controller.get_my_progression)
