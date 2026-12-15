from typing import Annotated, Literal
from uuid import UUID

from fastapi import Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from museum_api.modules.auth.middleware import RequiredUser

from . import service


Page = Annotated[int, Query(ge=1, le=100_000)]
ProductId = Annotated[int, Field(strict=True, ge=1, le=9_007_199_254_740_991)]
Quantity = Annotated[int, Field(strict=True, ge=1, le=99)]
Money = Annotated[int, Field(strict=True, ge=0, le=9_007_199_254_740_991)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Address = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=250)]
Status = Literal["pending", "confirmed", "shipping", "delivered", "cancelled", "returning", "returned"]


class OrderLine(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_id: ProductId
    quantity: Quantity


class QuotedLine(OrderLine):
    unit_price_vnd: Money


def unique_products(items):
    if len({item.product_id for item in items}) != len(items):
        raise ValueError("Sản phẩm trong đơn phải là duy nhất.")
    return items


class QuoteInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: Annotated[list[OrderLine], Field(min_length=1, max_length=50)]
    check_items = field_validator("items")(unique_products)


class OrderInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: Annotated[list[QuotedLine], Field(min_length=1, max_length=50)]
    request_id: UUID
    shipping_fee_vnd: Money
    recipient_name: Text
    recipient_phone: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?[0-9]{9,15}$")]
    shipping_province: Text
    shipping_ward: Text
    shipping_address_line: Address
    shipping_note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=250)] = ""
    check_items = field_validator("items")(unique_products)


class StatusInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["confirmed", "shipping", "delivered", "cancelled", "returning", "returned"]
    reason: Address | None = None
    tracking_code: Text | None = None
    restock: Annotated[dict[int, Annotated[int, Field(strict=True, ge=0, le=99)]], Field(max_length=50)] | None = None


def handle_order_error(_request, error: service.OrderError):
    return JSONResponse(error.payload, status_code=error.status, headers={"Cache-Control": "no-store"})


def quote(request: Request, user: RequiredUser, payload: QuoteInput):
    return service.quote(payload.model_dump()["items"], request.app.state.souvenir_shipping_fee_vnd)


def create(request: Request, user: RequiredUser, payload: OrderInput):
    order, created = service.create_order(
        user.id, payload.model_dump(mode="json"), request.app.state.souvenir_shipping_fee_vnd
    )
    return JSONResponse(jsonable_encoder(order), status_code=201 if created else 200,
                        headers={"Cache-Control": "no-store"})


def list_mine(user: RequiredUser, page: Page = 1):
    return service.list_orders(user.id, None, page)


def detail(code: str, user: RequiredUser):
    return service.get_order(code, user.id)


def cancel(code: str, user: RequiredUser):
    return service.change_status(code, user.id, "cancelled", reason="Khách yêu cầu hủy.")


def list_admin(page: Page = 1, status: Status | None = None):
    return service.list_orders(None, status, page)


def detail_admin(code: str):
    return service.get_order(code, None)


def change_status(code: str, payload: StatusInput):
    return service.change_status(code, None, **payload.model_dump())
