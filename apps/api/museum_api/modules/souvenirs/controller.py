from typing import Annotated
from urllib.parse import unquote, urlsplit

from fastapi import HTTPException, Path, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from . import service


ProductId = Annotated[int, Path(ge=1, le=9_223_372_036_854_775_807)]


class ProductInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""
    image_url: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    price_vnd: Annotated[int, Field(strict=True, ge=0, le=1_000_000_000_000)]
    is_active: bool = True

    @field_validator("image_url")
    @classmethod
    def validate_image_url(cls, value: str):
        url = urlsplit(value)
        path = unquote(url.path)
        if "\\" not in value and "\\" not in path:
            if value.startswith("/assets/") and len(path) > len("/assets/") and ".." not in path.split("/"):
                return value
            if url.scheme == "https" and url.hostname and url.username is None:
                return value
        raise ValueError("Dùng đường dẫn /assets/ hoặc URL HTTPS hợp lệ.")


# Form sửa dùng ProductInput. Ảnh nhận đường dẫn /assets/ hoặc URL HTTPS hợp lệ.

class ProductCreateInput(ProductInput):
    stock_quantity: Annotated[int, Field(strict=True, ge=0, le=2_147_483_647)] = 0


# Tồn kho ban đầu chỉ thuộc yêu cầu tạo sản phẩm.

class StockInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    delta: Annotated[int, Field(strict=True, ge=-2_147_483_647, le=2_147_483_647)]

    @field_validator("delta")
    @classmethod
    def nonzero_delta(cls, value: int):
        if value == 0:
            raise ValueError("Mức điều chỉnh phải khác 0.")
        return value


# Mức điều chỉnh là số nguyên khác 0. Database kiểm tra số tồn mới trước khi ghi.

def list_public(page: Annotated[int, Query(ge=1, le=100_000)] = 1):
    return service.list_public(page)


# FastAPI kiểm tra số trang từ query string trước khi gọi service.

def list_admin():
    return service.list_admin()


def preview_cart(ids: Annotated[list[Annotated[int, Field(ge=1, le=9_007_199_254_740_991)]], Query(min_length=1, max_length=50)]):
    return service.preview_cart(ids)


# Router kiểm tra quyền quản trị trước khi chạy hàm lấy danh sách.

def create(payload: ProductCreateInput):
    try:
        return service.create_product(payload.model_dump())
    except service.ProductConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


# Tạo thành công trả 201 theo khai báo của router. Trùng slug trả 409.

def update(product_id: ProductId, payload: ProductInput):
    try:
        return service.update_product(product_id, payload.model_dump())
    except service.ProductNotFound as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


# Form sửa gửi dữ liệu nội dung. ID không tồn tại trả 404.

def update_stock(product_id: ProductId, payload: StockInput):
    try:
        return service.adjust_stock(product_id, payload.delta)
    except service.ProductNotFound as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except service.ProductConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error

# API chỉnh tồn trả bản ghi mới để giao diện lấy số tồn sau khi cập nhật.
