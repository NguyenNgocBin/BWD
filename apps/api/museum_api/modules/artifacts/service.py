import re #tim va thay the tu bang bieu thuc chinh quy
import unicodedata #chuan hoa ki tu

from . import repository

#tao loi chuong trinh ko the tao duoc duong dan
class ArtifactConflict(Exception):
    pass

# kiem tra  quyen quan ly hien tai

def can_manage_artifacts(user_id: int) -> bool:
    return repository.is_admin(user_id)

# lay danh sach hien vat da duyet
def list_published():
    return repository.list_published()

#tao hien vat va tao duong dan
def create_artifact(data: dict):
    name = data["name"].lower().replace("đ", "d")
    normalized = unicodedata.normalize("NFKD", name)
    ascii_name = normalized.encode("ascii", "ignore").decode("ascii")
    base_slug = re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-") or "hien-vat"

    for number in range(1,101):

        slug = base_slug if number == 1 else f"{base_slug}-{number}"
        artifact = repository.insert_draft(slug, data)
        if artifact is not None:
            return artifact

    raise ArtifactConflict("Không tạo được đường dẫn duy nhất cho hiện vật.")

def list_for_admin():
    return repository.list_for_admin()


class ArtifactNotFound(Exception):
    pass


def update_artifact(artifact_id: int, data: dict):
    artifact = repository.update_artifact(artifact_id, data)
    if artifact is None:
        raise ArtifactNotFound("Không tìm thấy hiện vật.")
    return artifact


#thay doi trang thai
def change_status(artifact_id: int, target: str):
    #dinh nghia quy tac
    allowed_from = {
        "published": ["draft", "hidden"],
        "hidden": ["published"],
    }

#cap nhat database
    artifact = repository.update_status(
        artifact_id, target, allowed_from[target]
    )
    if artifact is not None:
        return artifact

    if not repository.artifact_exists(artifact_id):
        raise ArtifactNotFound("Không tìm thấy hiện vật.")

    raise ArtifactConflict("Không thể chuyển từ trạng thái hiện tại.")

def delete_artifact(artifact_id: int):
    if repository.delete_draft(artifact_id) is not None:
        return

    if not repository.artifact_exists(artifact_id):
        raise ArtifactNotFound("Không tìm thấy hiện vật.")

    raise ArtifactConflict("Chỉ có thể xóa hiện vật đang ở trạng thái nháp.")



def list_published_page(page: int):

    # Quy định số hiện vật tối đa trên mỗi trang
    page_size = 4

    # Tính số bản ghi cần bỏ qua
    offset = (page - 1) * page_size

    # Đếm tổng số hiện vật đã xuất bản
    total = repository.count_published()

    # Tính tổng số trang và làm tròn lên
    total_pages = (total + page_size - 1) // page_size

    # Truy vấn tối đa 4 hiện vật của trang hiện tại
    items = repository.list_published_page(page_size, offset)

    # Trả về dữ liệu và thông tin phân trang
    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": total_pages,
    }