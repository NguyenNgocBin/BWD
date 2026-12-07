import logging

from museum_api.core.http import private_json
from museum_api.modules.auth.middleware import RequiredUser
from . import service as progression_service


LOGGER = logging.getLogger("uvicorn.error.progression")


def get_my_progression(user: RequiredUser):
    try:
        # Thành tựu đã được đánh giá ngay sau khi lưu phiên chơi.
        result = progression_service.get_user_progression(user.id)
        return private_json({"message": "Lấy tiến độ thành công.", **result})
    except Exception:
        LOGGER.exception("Không thể tải thành tựu và nhiệm vụ")
        return private_json({"message": "Không thể tải thành tựu và nhiệm vụ lúc này."}, 500)
