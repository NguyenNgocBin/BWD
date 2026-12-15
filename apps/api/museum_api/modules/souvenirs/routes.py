from fastapi import APIRouter, Depends, HTTPException

from museum_api.modules.auth.middleware import RequiredUser

from . import controller


def require_souvenir_admin(user: RequiredUser):
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Bạn không có quyền quản lý đồ lưu niệm.")


# RequiredUser kiểm tra phiên. Tài khoản thiếu quyền quản trị nhận 403.

public_router = APIRouter(prefix="/api/v1/souvenirs", tags=["Đồ lưu niệm"])
admin_router = APIRouter(
    prefix="/api/v1/admin/souvenirs",
    tags=["Quản lý đồ lưu niệm"],
    dependencies=[Depends(require_souvenir_admin)],
)

# Prefix và dependency của router quản trị áp dụng cho tất cả endpoint thuộc router này.

public_router.get("")(controller.list_public)
public_router.get("/cart-preview")(controller.preview_cart)
admin_router.get("")(controller.list_admin)
admin_router.post("", status_code=201)(controller.create)
admin_router.put("/{product_id}")(controller.update)
admin_router.patch("/{product_id}/stock")(controller.update_stock)

# GET đọc danh mục, POST tạo, PUT sửa nội dung và PATCH thay đổi tồn kho.
