from typing import Annotated

from fastapi import Depends, Request

from .identity import access_from_request, resolve_identity
from .repository import User
from .service import AuthError


def _request_user(request: Request, *, optional: bool):
    try:
        token = access_from_request(request.headers)
        if optional and token is None:
            return None
        return resolve_identity(token).user
    except AuthError as error:
        error.headers = {**(error.headers or {}), "Cache-Control": "no-store"}
        raise


def require_user(request: Request):
    return _request_user(request, optional=False)


def optional_user(request: Request):
    return _request_user(request, optional=True)


RequiredUser = Annotated[User, Depends(require_user)]
OptionalUser = Annotated[User | None, Depends(optional_user)]
