from fastapi import APIRouter, Depends, HTTPException, Response

from museum_api.modules.auth.middleware import RequiredUser

from . import controller, service


def require_order_admin(user: RequiredUser):
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Bạn không có quyền quản lý đơn hàng.")


def disable_cache(response: Response):
    response.headers["Cache-Control"] = "no-store"


orders = APIRouter(prefix="/api/v1/orders", tags=["Đơn hàng"], dependencies=[Depends(disable_cache)])
admin_orders = APIRouter(prefix="/api/v1/admin/orders", tags=["Quản lý đơn hàng"],
                         dependencies=[Depends(require_order_admin), Depends(disable_cache)])

orders.post("/quote")(controller.quote)
orders.post("", status_code=201)(controller.create)
orders.get("")(controller.list_mine)
orders.get("/{code}")(controller.detail)
orders.post("/{code}/cancel")(controller.cancel)
admin_orders.get("")(controller.list_admin)
admin_orders.get("/{code}")(controller.detail_admin)
admin_orders.patch("/{code}/status")(controller.change_status)


def register_order_routes(app):
    app.include_router(orders)
    app.include_router(admin_orders)
    app.add_exception_handler(service.OrderError, controller.handle_order_error)
