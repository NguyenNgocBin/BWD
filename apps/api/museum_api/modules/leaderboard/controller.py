import logging

from fastapi import Request

from museum_api.core.http import first_query_value, private_json
from museum_api.modules.auth.middleware import OptionalUser
from . import service as leaderboard_service


LOGGER = logging.getLogger("uvicorn.error.leaderboard")


def get_leaderboard(request: Request, user: OptionalUser):
    try:
        result = leaderboard_service.get_leaderboard(
            first_query_value(request, "scope"),
            first_query_value(request, "limit"),
            user,
            first_query_value(request, "period"),
            first_query_value(request, "group"),
        )
        return private_json(result)
    except leaderboard_service.LeaderboardError as error:
        return private_json({"message": error.message}, error.status_code)
    except Exception:
        LOGGER.exception("Không thể tải bảng xếp hạng")
        return private_json({"message": "Không thể tải bảng xếp hạng lúc này. Vui lòng thử lại."}, 500)
