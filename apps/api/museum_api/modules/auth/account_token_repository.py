from museum_api.infrastructure.database import connection as db


VERIFY_EMAIL = "verify_email"
RESET_PASSWORD = "reset_password"
ENROLL_PASSWORD = "enroll_password"


def _session_active(cursor, session_id, user_id):
    cursor.execute(
        """
        select 1 from auth_sessions
        where id = %s and user_id = %s and revoked_at is null and expires_at > now()
        for update
        """,
        (session_id, user_id),
    )
    return bool(cursor.fetchone())


def _lock_eligible_user(cursor, user_id, purpose, session_id):
    cursor.execute("select email, email_verified_at, password_hash from users where id = %s for update", (user_id,))
    user = cursor.fetchone()
    if not user:
        return None
    if purpose == VERIFY_EMAIL:
        return user if not user["email_verified_at"] else None
    if purpose == RESET_PASSWORD:
        return user if user["email_verified_at"] and user["password_hash"] else None
    if not user["email_verified_at"] or user["password_hash"] or not _session_active(cursor, session_id, user_id):
        return None
    cursor.execute("select 1 from auth_identities where provider = 'google' and user_id = %s", (user_id,))
    return user if cursor.fetchone() else None


def issue(user_id, purpose, digest, expires_seconds, expected_email, session_id=None):
    with db.get_connection() as connection, connection.cursor() as cursor:
        cursor.execute("delete from auth_account_tokens where expires_at <= now()")
        user = _lock_eligible_user(cursor, user_id, purpose, session_id)
        if not user or user["email"] != expected_email:
            return None
        cursor.execute(
            """
            insert into auth_account_tokens (token_hash, purpose, user_id, email, session_id, expires_at)
            values (%s, %s, %s, %s, %s, now() + %s * interval '1 second')
            """,
            (digest, purpose, user_id, user["email"], session_id, expires_seconds),
        )
        return user["email"]


def consume(purpose, digest, *, user_id=None, session_id=None, new_hash=None):
    with db.get_connection() as connection, connection.cursor() as cursor:
        cursor.execute(
            """
            select user_id from auth_account_tokens
            where purpose = %s and token_hash = %s and consumed_at is null and expires_at > clock_timestamp()
              and session_id is not distinct from %s::uuid
            """,
            (purpose, digest, session_id),
        )
        token = cursor.fetchone()
        if not token or (user_id is not None and token["user_id"] != user_id):
            return None
        owner_id = token["user_id"]
        user = _lock_eligible_user(cursor, owner_id, purpose, session_id)
        if not user:
            return None
        cursor.execute(
            """
            update auth_account_tokens set consumed_at = clock_timestamp()
            where purpose = %s and token_hash = %s and email = %s
              and consumed_at is null and expires_at > clock_timestamp()
            """,
            (purpose, digest, user["email"]),
        )
        if not cursor.rowcount:
            return None

        if purpose == VERIFY_EMAIL:
            cursor.execute("update users set email_verified_at = now(), updated_at = now() where id = %s", (owner_id,))
            invalidated_purposes = (VERIFY_EMAIL,)
        else:
            cursor.execute("update users set password_hash = %s, updated_at = now() where id = %s", (new_hash, owner_id))
            cursor.execute("update auth_sessions set revoked_at = now() where user_id = %s and revoked_at is null", (owner_id,))
            invalidated_purposes = (RESET_PASSWORD, ENROLL_PASSWORD)
        cursor.execute(
            """
            update auth_account_tokens set consumed_at = now()
            where user_id = %s and purpose = any(%s) and consumed_at is null
            """,
            (owner_id, list(invalidated_purposes)),
        )
        return owner_id
