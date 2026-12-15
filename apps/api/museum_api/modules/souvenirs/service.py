import re
import unicodedata

from . import repository


class ProductNotFound(Exception):
    pass


class ProductConflict(Exception):
    pass


# Controller chuyển các lỗi nghiệp vụ trên thành mã HTTP tương ứng.

def list_public(page: int):
    page_size = 8
    rows = repository.list_active(page_size + 1, (page - 1) * page_size)
    return {"items": rows[:page_size], "page": page, "has_next": len(rows) > page_size}


# Lấy thêm một dòng để biết có trang sau, rồi trả tối đa 8 sản phẩm cho giao diện.

def list_admin():
    return repository.list_for_admin()


def preview_cart(product_ids: list[int]):
    return repository.list_cart_products(product_ids)


# Danh sách admin lấy cả sản phẩm đã ẩn để người quản trị có thể mở bán lại.

def create_product(data: dict):
    name = data["name"].lower().replace("đ", "d")
    letters = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", letters).strip("-") or "do-luu-niem"
    product = repository.insert_product(slug, data)
    if product is None:
        raise ProductConflict("Đã có sản phẩm với đường dẫn này. Hãy dùng tên khác.")
    return product


# Slug được tạo từ tên đã bỏ dấu. Nếu slug trùng, service báo xung đột.

def update_product(product_id: int, data: dict):
    product = repository.update_product(product_id, data)
    if product is None:
        raise ProductNotFound("Không tìm thấy sản phẩm.")
    return product


# Service báo không tìm thấy khi truy vấn cập nhật không trả về sản phẩm.

def adjust_stock(product_id: int, delta: int):
    product = repository.adjust_stock(product_id, delta)
    if product is not None:
        return product
    if not repository.product_exists(product_id):
        raise ProductNotFound("Không tìm thấy sản phẩm.")
    raise ProductConflict("Điều chỉnh này làm tồn kho vượt giới hạn cho phép.")

# Nếu sản phẩm tồn tại nhưng phép chỉnh tồn bị từ chối, API trả 409.
