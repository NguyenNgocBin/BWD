from museum_api.infrastructure.database import connection as db


PRODUCT_COLUMNS = "id, slug, name, description, image_url, price_vnd, stock_quantity, is_active"


def list_active(limit: int, offset: int):
    return db.fetch_all(
        f"""
        select {PRODUCT_COLUMNS} from souvenir_products
        where is_active
        order by id desc
        limit %s offset %s
        """,
        (limit, offset),
    )


# Truy vấn lọc sản phẩm đang bán rồi dùng LIMIT và OFFSET để lấy đúng trang.

def list_for_admin():
    return db.fetch_all(f"select {PRODUCT_COLUMNS} from souvenir_products order by id desc")


def list_cart_products(product_ids: list[int]):
    return db.fetch_all(
        f"select {PRODUCT_COLUMNS} from souvenir_products where is_active and id = any(%s)",
        (product_ids,),
    )


# Danh sách admin gồm cả sản phẩm đang bán và đã ẩn.

def insert_product(slug: str, data: dict):
    return db.fetch_one(
        f"""
        insert into souvenir_products (slug, name, description, image_url, price_vnd, stock_quantity, is_active)
        values (%(slug)s, %(name)s, %(description)s, %(image_url)s, %(price_vnd)s, %(stock_quantity)s, %(is_active)s)
        on conflict (slug) do nothing
        returning {PRODUCT_COLUMNS}
        """,
        {**data, "slug": slug},
    )


# INSERT trả None khi slug đã tồn tại nhờ ràng buộc duy nhất trong database.

def update_product(product_id: int, data: dict):
    return db.fetch_one(
        f"""
        update souvenir_products
        set name = %(name)s, description = %(description)s, image_url = %(image_url)s,
            price_vnd = %(price_vnd)s, is_active = %(is_active)s, updated_at = now()
        where id = %(id)s
        returning {PRODUCT_COLUMNS}
        """,
        {**data, "id": product_id},
    )


# Sửa thông tin giữ nguyên slug và tồn kho hiện tại.

def adjust_stock(product_id: int, delta: int):
    return db.fetch_one(
        f"""
        update souvenir_products
        set stock_quantity = stock_quantity::bigint + %s, updated_at = now()
        where id = %s and stock_quantity::bigint + %s between 0 and 2147483647
        returning {PRODUCT_COLUMNS}
        """,
        (delta, product_id, delta),
    )


# Điều kiện ngay trong UPDATE chặn tồn âm hoặc tràn số. Delta dương thêm hàng, delta âm bớt hàng.

def product_exists(product_id: int) -> bool:
    return db.fetch_one("select 1 from souvenir_products where id = %s", (product_id,)) is not None

# Service dùng kiểm tra này để phân biệt sản phẩm không tồn tại với mức điều chỉnh kho không hợp lệ.
