"""HTTP behavior shared by the game, progression, leaderboard and chat routers."""

from html import escape

from fastapi import Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel


async def read_json(request: Request, model: type[BaseModel]):
    """Leave payload coercion and error messages to the existing domain services."""
    media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if media_type != "application/json" and not (
        media_type.startswith("application/") and media_type.endswith("+json")
    ):
        return {}
    try:
        payload = await request.json() or {}
    except ValueError:
        return {}
    if not isinstance(payload, dict):
        return payload
    return model.model_validate(payload).model_dump(exclude_unset=True)


def first_query_value(request: Request, name: str):
    return next(iter(request.query_params.getlist(name)), None)


def private_json(payload, status_code=200):
    return JSONResponse(payload, status_code, headers={"Cache-Control": "private, no-store"})


def add_http_route(router, path, endpoint, *, method="GET", status_code=200, **kwargs):
    """Register the business method and its established HEAD / OPTIONS behavior."""
    router.add_api_route(path, endpoint, methods=[method], status_code=status_code, **kwargs)
    methods = [method, "OPTIONS"]
    if method == "GET":
        router.add_api_route(path, endpoint, methods=["HEAD"], include_in_schema=False)
        methods.insert(1, "HEAD")

    async def options():
        return Response(media_type="text/html", headers={"Allow": ", ".join(methods)})

    router.add_api_route(path, options, methods=["OPTIONS"], include_in_schema=False)


async def redirect_to_trailing_slash(request: Request):
    location = str(request.url.replace(path=request.url.path + "/"))
    link = escape(location)
    return HTMLResponse(
        "<!doctype html>\n<html lang=en>\n<title>Redirecting...</title>\n"
        "<h1>Redirecting...</h1>\n"
        f'<p>You should be redirected automatically to the target URL: <a href="{link}">{link}</a>. If not, click the link.\n',
        status_code=308,
        headers={"Location": location},
    )
