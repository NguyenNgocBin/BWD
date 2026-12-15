from typing import Annotated, Literal  #khai bao kieu cu=huoi co them dieu kien
from urllib.parse import unquote, urlsplit
#urlsplit = tach urll thanh cac phan nhu giao thuc,..
#unquote = giai ma ki tu url



from fastapi import HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator
from . import images, service

#quy dinh chuoi
ShortText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=250)
]

LongText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10_000)
]

#Dinh nghia cau truc du lieu dau vao

class ArtifactInput(BaseModel):
    model_config = ConfigDict(extra="forbid") # cau hinh Pydantic - tu choi nhung truong khong duoc khai bao trong model

    name: ShortText
    artifact_type: ShortText
    era: ShortText
    discovery_location: ShortText
    image_url: ShortText
    description: LongText

    #kiem tra rieng truong anh
    @field_validator("image_url")
    @classmethod
    def validate_image_url(cls, value:str) -> str:
        url  = urlsplit(value) #neu url hop le thi tra ve value
        path = unquote(url.path)

        if value.startswith(images.IMAGE_ROUTE):
            name = value.removeprefix(images.IMAGE_ROUTE)
            if images.IMAGE_NAME.fullmatch(name) and images.image_exists(name):
                return value
            raise ValueError("Ảnh tải lên không tồn tại.")

        #duong dan anh noi bo
        if "\\" not in value and "\\" not in path:
            if value.startswith("/assets/") and len(path) > len("/assets/"):
                if ".." not in path.split("/"):
                    return value


            if url.scheme == "https" and url.hostname and url.username is None:
                return value

        raise ValueError("Ảnh phải là đường dẫn /assets/ hoặc URL HTTPS.")

#lay danh sach hien vat cong khai

def list_public(
    page: Annotated[int | None, Query(ge=1, le=1_000_000)] = None,
    q: Annotated[str, Query(max_length=250)] = "",
):
    name = q.strip()
    if page is None and not name:
        return service.list_published()
    return service.list_published_page(page or 1, name)


async def upload_image(request: Request):
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > images.MAX_IMAGE_BYTES:
            raise HTTPException(status_code=413, detail="Ảnh phải nhỏ hơn hoặc bằng 5 MB.")
        data.extend(chunk)
    try:
        url = await run_in_threadpool(images.save_image, data)
    except ValueError as error:
        raise HTTPException(status_code=415, detail=str(error)) from error
    return {"image_url": url}


def get_image(filename: str):
    if not images.IMAGE_NAME.fullmatch(filename):
        raise HTTPException(status_code=404, detail="Không tìm thấy ảnh.")
    image = images.get_published_image(filename)
    if image is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy ảnh.")
    return Response(
        bytes(image["content"]),
        media_type=image["content_type"],
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"},
    )


def get_public(slug: str):
    try:
        return service.get_published_artifact(slug)
    except service.ArtifactNotFound as error:
        raise HTTPException(status_code=404, detail=str(error)) from error

#tao hien vat
def create(payload: ArtifactInput):
    try:
        return service.create_artifact(payload.model_dump())
    except service.ArtifactConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error

def list_admin():
    return service.list_for_admin()


#sua
def update(artifact_id: int, payload: ArtifactInput):
    try:
        return service.update_artifact(artifact_id, payload.model_dump())
    except service.ArtifactNotFound as error:
        raise HTTPException(status_code=404, detail=str(error)) from error

#xoa ban nhap
def delete(artifact_id: int):
    try:
        service.delete_artifact(artifact_id)
    except service.ArtifactNotFound as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except service.ArtifactConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error

    return Response(status_code=204)

class ArtifactStatusInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["published", "hidden"]


def change_status(artifact_id: int, payload: ArtifactStatusInput):
    try:
        return service.change_status(artifact_id, payload.status)
    except service.ArtifactNotFound as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except service.ArtifactConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
