from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from museum_api.infrastructure.database import connection as db

from . import audit
from .repository import row_to_user
from .tokens import new_refresh_token, refresh_session_id, token_hash


_REPLAY_GRACE = timedelta(seconds=5)
REMEMBERED_LIFETIME = timedelta(days=30)
BROWSER_LIFETIME = timedelta(hours=12)


class RefreshConflict(Exception):
    pass


@dataclass(frozen=True)
class Session:
    id: str
    user_id: int
    refresh_token: str
    expires_at: datetime
    remember: bool


def create_session(user, remember, *, password_login=False, upgraded_hash=None, google_subject=None):
    session_id = str(uuid4())
    token = new_refresh_token(session_id)
    expires_at = datetime.now(timezone.utc) + (REMEMBERED_LIFETIME if remember else BROWSER_LIFETIME)
    with db.get_connection() as connection, connection.cursor() as cursor:
        cursor.execute(
            "select password_hash, email_verified_at, email_verification_required from users where id = %s for update",
            (user.id,),
        )
        row = cursor.fetchone()
        if not row or (password_login and row["password_hash"] != user.password_hash):
            return None
        if password_login and row["email_verification_required"] and not row["email_verified_at"]:
            return None
        if google_subject is not None:
            cursor.execute(
                "select 1 from auth_identities where provider = 'google' and subject = %s and user_id = %s",
                (google_subject, user.id),
            )
            if not cursor.fetchone():
                return None
        if upgraded_hash:
            cursor.execute("update users set password_hash = %s where id = %s", (upgraded_hash, user.id))
        cursor.execute("delete from auth_sessions where expires_at <= now()")
        cursor.execute(
            """
            insert into auth_sessions (id, user_id, refresh_hash, remember, expires_at)
            values (%s, %s, %s, %s, %s)
            """,
            (session_id, user.id, token_hash(token), remember, expires_at),
        )
    return Session(session_id, user.id, token, expires_at, remember)


def active_user(user_id, session_id):
    return row_to_user(db.fetch_one(
        """
        select u.*
        from auth_sessions s join users u on u.id = s.user_id
        where s.id = %s and s.user_id = %s and s.revoked_at is null and s.expires_at > now()
        """,
        (session_id, user_id),
    ))


def rotate_refresh(presented_token):
    session_id = refresh_session_id(presented_token)
    if not session_id:
        return None
    presented_hash = token_hash(presented_token)
    with db.get_connection() as connection, connection.cursor() as cursor:
        cursor.execute(
            """
            select user_id, refresh_hash, remember, expires_at
            from auth_sessions
            where id = %s and revoked_at is null and expires_at > clock_timestamp()
            for update
            """,
            (session_id,),
        )
        row = cursor.fetchone()
        if not row:
            return None
        if presented_hash == row["refresh_hash"]:
            replacement = new_refresh_token(session_id)
            cursor.execute(
                """
                insert into auth_spent_refresh_tokens (session_id, token_hash, used_at)
                values (%s, %s, clock_timestamp())
                """,
                (session_id, presented_hash),
            )
            cursor.execute("update auth_sessions set refresh_hash = %s where id = %s", (token_hash(replacement), session_id))
        else:
            cursor.execute(
                """
                select clock_timestamp() - used_at as age
                from auth_spent_refresh_tokens where session_id = %s and token_hash = %s
                """,
                (session_id, presented_hash),
            )
            spent = cursor.fetchone()
            if not spent:
                return None
            if spent["age"] > _REPLAY_GRACE:
                cursor.execute("update auth_sessions set revoked_at = now() where id = %s", (session_id,))
                audit.record("session_revoked", "refresh_replay", row["user_id"])
                return None
            # Another tab may still be waiting for Set-Cookie. Do not issue any token in this response.
            raise RefreshConflict()
        return Session(session_id, row["user_id"], replacement, row["expires_at"], row["remember"])


def revoke_session(presented_token, session_id):
    refresh_id = refresh_session_id(presented_token)
    if refresh_id:
        presented_hash = token_hash(presented_token)
        # Lock before checking the spent entry so a concurrent refresh commits first.
        with db.get_connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "select refresh_hash from auth_sessions where id = %s and revoked_at is null for update",
                (refresh_id,),
            )
            row = cursor.fetchone()
            if row:
                matches = row["refresh_hash"] == presented_hash
                if not matches:
                    cursor.execute(
                        "select 1 from auth_spent_refresh_tokens where session_id = %s and token_hash = %s",
                        (refresh_id, presented_hash),
                    )
                    matches = bool(cursor.fetchone())
                if matches:
                    cursor.execute("update auth_sessions set revoked_at = now() where id = %s", (refresh_id,))
                    if session_id == refresh_id:
                        return
    if session_id:
        db.execute(
            "update auth_sessions set revoked_at = now() where id = %s and revoked_at is null",
            (session_id,),
        )


def revoke_all_sessions(user_id):
    with db.get_connection() as connection, connection.cursor() as cursor:
        cursor.execute("select id from users where id = %s for update", (user_id,))
        cursor.execute(
            "update auth_sessions set revoked_at = now() where user_id = %s and revoked_at is null",
            (user_id,),
        )
