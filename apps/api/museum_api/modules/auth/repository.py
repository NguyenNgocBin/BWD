import dataclasses
from datetime import datetime

import museum_api.infrastructure.database.connection as db


@dataclasses.dataclass
class User:
    id: int
    username: str
    email: str
    password_hash: str | None
    avatar: str
    total_score: int
    class_group: str | None
    email_verified_at: datetime | None = None
    email_verification_required: bool = False
    is_admin: bool = False


# Chuyen du lieu dang dict tu database thanh doi tuong User de de su dung.
def row_to_user(row):
    if not row:
        return None

    return User(
        id=row["id"],
        username=row["username"],
        email=row["email"],
        password_hash=row["password_hash"],
        avatar=row["avatar"],
        total_score=row["total_score"],
        class_group=row.get("class_group"),
        email_verified_at=row.get("email_verified_at"),
        email_verification_required=row.get("email_verification_required", False),
        is_admin=bool(row.get("is_admin", False)),
    )


# Tim user theo id de phuc vu xac thuc va lay ho so.
def find_user_by_id(user_id):
    row = db.fetch_one(
        """
        select *
        from users
        where id = %s
        """,
        (user_id,),
    )
    return row_to_user(row)


# Tim user theo email de kiem tra dang nhap va trung lap.
def find_user_by_email(email):
    row = db.fetch_one(
        """
        select *
        from users
        where email = %s
        """,
        (email,),
    )
    return row_to_user(row)


# Tim user theo username de kiem tra trung lap khi dang ky va cap nhat.
def find_user_by_username(username):
    row = db.fetch_one(
        """
        select *
        from users
        where username = %s
        """,
        (username,),
    )
    return row_to_user(row)


# Tao user moi trong bang users va tra ve du lieu vua duoc tao.
def create_user(username, email, password_hash, *, verify_email=False):
    row = db.execute(
        """
        insert into users (username, email, password_hash, email_verification_required)
        values (%s, %s, %s, %s)
        returning *
        """,
        (username, email, password_hash, verify_email),
        fetch_one_result=True,
    )
    return row_to_user(row)


# Cap nhat mat khau moi cho user theo id.
def update_user_password(user_id, previous_hash, password_hash):
    with db.get_connection() as connection, connection.cursor() as cursor:
        cursor.execute(
            """
            update users
            set password_hash = %s, updated_at = now()
            where id = %s and password_hash = %s
            """,
            (password_hash, user_id, previous_hash),
        )
        if not cursor.rowcount:
            return False
        cursor.execute(
            "update auth_sessions set revoked_at = now() where user_id = %s and revoked_at is null",
            (user_id,),
        )
        cursor.execute(
            """
            update auth_account_tokens set consumed_at = now()
            where user_id = %s and purpose in ('reset_password', 'enroll_password') and consumed_at is null
            """,
            (user_id,),
        )
        return True


# Cap nhat thong tin ho so va tra ve user sau khi luu.
def update_user_profile(user_id, *, username, email, avatar, class_group, update_group, confirmed_hash):
    row = db.execute(
        """
        update users
        set username = coalesce(%s, username),
            email = coalesce(%s, email),
            email_verified_at = case when %s then null else email_verified_at end,
            email_verification_required = email_verification_required or %s,
            avatar = coalesce(%s, avatar),
            class_group = case when %s then %s else class_group end,
            updated_at = now()
        where id = %s and (not %s or password_hash = %s)
        returning *
        """,
        (username, email, email is not None, email is not None, avatar, update_group, class_group,
         user_id, email is not None, confirmed_hash),
        fetch_one_result=True,
    )
    return row_to_user(row)
