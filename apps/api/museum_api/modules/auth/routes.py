from fastapi import APIRouter, Depends

from . import controller
from .config import AUTH_PATH


auth_router = APIRouter(prefix=AUTH_PATH, tags=["Xác thực"])
protected_origin = [Depends(controller.require_origin)]

auth_router.get("/options")(controller.auth_options)
auth_router.post("/register", status_code=201, dependencies=protected_origin)(controller.register)
auth_router.post("/login", dependencies=protected_origin)(controller.login)
auth_router.post("/refresh", dependencies=protected_origin)(controller.refresh)
auth_router.get("/me")(controller.me)
auth_router.post("/logout", dependencies=protected_origin)(controller.logout)
auth_router.post("/logout-all", dependencies=protected_origin)(controller.logout_all)
auth_router.put("/profile", dependencies=protected_origin)(controller.update_profile)
auth_router.put("/change-password", dependencies=protected_origin)(controller.change_password)
auth_router.post("/google/start", dependencies=protected_origin)(controller.google_login)
auth_router.post("/google/link", dependencies=protected_origin)(controller.google_link)
auth_router.post("/google/unlink", dependencies=protected_origin)(controller.google_unlink)
auth_router.get("/google/callback", include_in_schema=False)(controller.google_callback)
