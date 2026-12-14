#Đây là file định nghĩa các API route cho phần hiện vật bằng FastAPI.
# Nó quy định URL nào được mở công khai, URL nào chỉ admin được dùng,
# và controller nào sẽ xử lý yêu cầu.

from fastapi import APIRouter, Depends, HTTPException
from museum_api.modules.auth.middleware import RequiredUser
from . import controller, service

#kiem tra quyen admin
def require_artifact_admin(user: RequiredUser):
    if not service.can_manage_artifacts(user.id):
        raise HTTPException(
            status_code=403,
            detail="Bạn không có quyền quản lý hiện vật.",
        )

#tao router cong khai
public_router = APIRouter(prefix="/api/v1/artifacts", tags = ["Hiện vật"])
#tao router danh cho admin
admin_router = APIRouter(
    prefix="/api/v1/admin/artifacts",
    tags=["Quản lý hiện vật"],
    dependencies=[Depends(require_artifact_admin)], #kiem tra quyen admin
)

#gan api vao router
public_router.get("")(controller.list_public)
public_router.get("/{slug}")(controller.get_public)
public_router.get("/images/{filename}")(controller.get_image)
admin_router.post("", status_code=201)(controller.create)
admin_router.post("/images", status_code=201)(controller.upload_image)
admin_router.get("")(controller.list_admin)

#dang ky router vao ung dun
def register_artifact_routes(application):
    application.include_router(public_router)
    application.include_router(admin_router)


admin_router.put("/{artifact_id}")(controller.update)
admin_router.patch("/{artifact_id}/status")(controller.change_status)
admin_router.delete("/{artifact_id}", status_code=204)(controller.delete)
