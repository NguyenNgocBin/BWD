from contextlib import contextmanager

from museum_api.infrastructure.database import connection as db


@contextmanager
def transaction():
    with db.get_connection() as connection, connection.cursor() as cursor:
        yield cursor


def lock_request(cursor, user_id, request_id):
    cursor.execute(
        "select pg_advisory_xact_lock(hashtextextended(%s, 0))",
        (f"souvenir-checkout:{user_id}:{request_id}",),
    )


def find_request(cursor, user_id, request_id):
    cursor.execute(
        "select * from orders where user_id = %s and request_id = %s",
        (user_id, str(request_id)),
    )
    return cursor.fetchone()


def find_products(cursor, product_ids, *, lock=False):
    query = """
        select id, name, price_vnd, stock_quantity, is_active
        from souvenir_products where id = any(%s) order by id
    """
    cursor.execute(query + (" for update" if lock else ""), (product_ids,))
    return cursor.fetchall()


def insert_order(cursor, data, items):
    cursor.execute(
        """
        insert into orders (
            order_code, user_id, request_id, request_fingerprint, recipient_name, recipient_phone,
            shipping_province, shipping_ward, shipping_address_line, shipping_note,
            subtotal_vnd, shipping_fee_vnd, total_vnd
        ) values (
            %(order_code)s, %(user_id)s, %(request_id)s, %(request_fingerprint)s, %(recipient_name)s,
            %(recipient_phone)s, %(shipping_province)s, %(shipping_ward)s, %(shipping_address_line)s,
            %(shipping_note)s, %(subtotal_vnd)s, %(shipping_fee_vnd)s, %(total_vnd)s
        )
        returning *
        """,
        data,
    )
    order = cursor.fetchone()
    cursor.executemany(
        """
        insert into order_items (order_id, product_id, product_name, unit_price_vnd, quantity)
        values (%(order_id)s, %(product_id)s, %(product_name)s, %(unit_price_vnd)s, %(quantity)s)
        """,
        [{**item, "order_id": order["id"]} for item in items],
    )
    cursor.executemany(
        "update souvenir_products set stock_quantity = stock_quantity - %(quantity)s, updated_at = now() where id = %(product_id)s",
        items,
    )
    return order


def list_orders(user_id, status, limit, offset):
    return db.fetch_all(
        """
        select order_code, status, recipient_name, total_vnd, created_at
        from orders
        where (%s::integer is null or user_id = %s)
          and (%s::text is null or status = %s)
        order by created_at desc, id desc
        limit %s offset %s
        """,
        (user_id, user_id, status, status, limit, offset),
    )


def get_order(cursor, code, user_id, *, lock=False):
    query = """
        select * from orders where order_code = %s
        and (%s::integer is null or user_id = %s)
    """
    cursor.execute(query + (" for update" if lock else ""), (code, user_id, user_id))
    return cursor.fetchone()


def get_items(cursor, order_id):
    cursor.execute(
        """
        select product_id, product_name, unit_price_vnd, quantity, restocked_quantity
        from order_items where order_id = %s order by product_id
        """,
        (order_id,),
    )
    return cursor.fetchall()


def update_status(cursor, order_id, status, reason, tracking_code):
    cursor.execute(
        """
        update orders
        set status = %s, status_reason = %s, tracking_code = coalesce(%s, tracking_code), updated_at = now()
        where id = %s returning *
        """,
        (status, reason, tracking_code, order_id),
    )
    return cursor.fetchone()


def restock_item(cursor, order_id, product_id, quantity):
    cursor.execute(
        """
        update souvenir_products
        set stock_quantity = stock_quantity::bigint + %s, updated_at = now()
        where id = %s and stock_quantity::bigint + %s <= 2147483647
        returning id
        """,
        (quantity, product_id, quantity),
    )
    if cursor.fetchone() is None:
        return False
    cursor.execute(
        "update order_items set restocked_quantity = %s where order_id = %s and product_id = %s",
        (quantity, order_id, product_id),
    )
    return True
