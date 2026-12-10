from fastapi import APIRouter

from museum_api.core.http import add_http_route
import museum_api.modules.chat.controller as chat_controller


chat_router = APIRouter(prefix="/api/v1/chat", tags=["Chat"])
add_http_route(chat_router, "/ask", chat_controller.ask, method="POST")
add_http_route(chat_router, "/feedback", chat_controller.feedback, method="POST")
add_http_route(chat_router, "/status", chat_controller.status)
