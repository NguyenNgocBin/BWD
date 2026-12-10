import logging


logger = logging.getLogger("uvicorn.error.auth")


def record(event, outcome, user_id=None):
    logger.info("auth_event=%s outcome=%s user_id=%s", event, outcome, user_id if user_id is not None else "-")
