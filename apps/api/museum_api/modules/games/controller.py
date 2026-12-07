import logging
from typing import Annotated, Any

from fastapi import Depends, Request
from pydantic import BaseModel

from museum_api.core.http import first_query_value, private_json, read_json
from museum_api.modules.auth.middleware import RequiredUser
from . import service as game_session_service


LOGGER = logging.getLogger("uvicorn.error.games")


class GameSessionInput(BaseModel):
    game_code: Any = None
    score: Any = None
    correct_count: Any = None
    wrong_count: Any = None
    total_questions: Any = None
    duration_seconds: Any = None
    best_streak: Any = None
    level_reached: Any = None
    accuracy: Any = None
    metadata: Any = None


async def _session_payload(request: Request):
    return await read_json(request, GameSessionInput)


def create_session(user: RequiredUser, data: Annotated[Any, Depends(_session_payload)]):
    try:
        result = game_session_service.create_user_game_session(user, data)
        return private_json(result, 201)
    except game_session_service.GameSessionError as error:
        return private_json({"message": error.message}, error.status_code)
    except Exception:
        LOGGER.exception("Không thể lưu kết quả chơi")
        return private_json({"message": "Không thể lưu kết quả chơi lúc này. Vui lòng thử lại."}, 500)


def get_my_sessions(request: Request, user: RequiredUser):
    try:
        result = game_session_service.get_my_recent_game_sessions(user, first_query_value(request, "limit"))
        return private_json(result)
    except game_session_service.GameSessionError as error:
        return private_json({"message": error.message}, error.status_code)
    except Exception:
        LOGGER.exception("Không thể tải lịch sử chơi")
        return private_json({"message": "Không thể tải lịch sử chơi lúc này. Vui lòng thử lại."}, 500)
