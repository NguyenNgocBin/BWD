import secrets

from museum_api.infrastructure.database import connection as db

from .config import GOOGLE_FLOW_SECONDS
from .repository import row_to_user
from .tokens import token_hash


class GoogleAccountConflict(Exception):
    pass


def save_flow(state, browser, verifier, nonce, remember, purpose, session_id):
    with db.get_connection() as connection, connection.cursor() as cursor:
        cursor.execute("delete from auth_google_flows where expires_at <= now()")
        cursor.execute(
            """
            insert into auth_google_flows (
                state_hash, browser_hash, code_verifier, nonce, remember, purpose, link_session_id, expires_at
            )
            values (%s, %s, %s, %s, %s, %s, %s, now() + %s * interval '1 second')
            """,
            (token_hash(state), token_hash(browser), verifier, nonce, remember, purpose, session_id, GOOGLE_FLOW_SECONDS),
        )


def consume_flow(state, browser):
    return db.execute(
        """
        delete from auth_google_flows
        where state_hash = %s and browser_hash = %s and expires_at > now()
        returning code_verifier, nonce, remember, purpose, link_session_id::text,
                  (select user_id from auth_sessions where id = auth_google_flows.link_session_id) as link_user_id
        """,
        (token_hash(state), token_hash(browser)),
        fetch_one_result=True,
    )


def user_has_google(user_id):
    return bool(db.fetch_one("select 1 from auth_identities where provider = 'google' and user_id = %s", (user_id,)))


def lock_google_subject(cursor, subject):
    cursor.execute("select pg_advisory_xact_lock(hashtextextended(%s, 0))", (f"google:{subject}",))


def get_or_create_google_user(subject, email):
    with db.get_connection() as connection, connection.cursor() as cursor:
        lock_google_subject(cursor, subject)
        cursor.execute(
            """
            select u.* from auth_identities a join users u on u.id = a.user_id
            where a.provider = 'google' and a.subject = %s
            """,
            (subject,),
        )
        existing = cursor.fetchone()
        if existing:
            return row_to_user(existing)
        if not email:
            raise GoogleAccountConflict("google_unverified_email")

        for _ in range(3):
            cursor.execute("select 1 from users where lower(email) = %s limit 1", (email,))
            if cursor.fetchone():
                raise GoogleAccountConflict("google_existing_email")
            cursor.execute(
                """
                insert into users (username, email, password_hash, email_verified_at)
                values (%s, %s, null, now())
                on conflict do nothing
                returning *
                """,
                (f"google-{secrets.token_hex(10)}", email),
            )
            new_user = cursor.fetchone()
            if new_user:
                cursor.execute(
                    "insert into auth_identities (provider, subject, user_id) values ('google', %s, %s)",
                    (subject, new_user["id"]),
                )
                return row_to_user(new_user)
        raise GoogleAccountConflict("google_failed")


def lock_authenticated_user(cursor, user_id, session_id):
    cursor.execute("select * from users where id = %s for update", (user_id,))
    user = row_to_user(cursor.fetchone())
    cursor.execute(
        """
        select id from auth_sessions
        where id = %s and user_id = %s and revoked_at is null and expires_at > now()
        for update
        """,
        (session_id, user_id),
    )
    if not user or not cursor.fetchone():
        raise GoogleAccountConflict("google_invalid_session")
    return user


def link_google_user(subject, user_id, session_id):
    with db.get_connection() as connection, connection.cursor() as cursor:
        lock_google_subject(cursor, subject)
        lock_authenticated_user(cursor, user_id, session_id)
        cursor.execute(
            """
            select subject, user_id from auth_identities
            where provider = 'google' and (user_id = %s or subject = %s)
            """,
            (user_id, subject),
        )
        linked = cursor.fetchall()
        if any(row["user_id"] == user_id and row["subject"] == subject for row in linked):
            return
        if linked:
            raise GoogleAccountConflict("google_already_linked")
        cursor.execute(
            "insert into auth_identities (provider, subject, user_id) values ('google', %s, %s)",
            (subject, user_id),
        )


def unlink_google_user(user_id, session_id, confirmed_password_hash):
    with db.get_connection() as connection, connection.cursor() as cursor:
        user = lock_authenticated_user(cursor, user_id, session_id)
        if not user.password_hash or user.password_hash != confirmed_password_hash:
            raise GoogleAccountConflict("google_password_required")
        if user.email_verification_required and not user.email_verified_at:
            raise GoogleAccountConflict("google_email_verification_required")
        cursor.execute("delete from auth_identities where provider = 'google' and user_id = %s", (user_id,))
        removed = bool(cursor.rowcount)
        if removed:
            cursor.execute(
                "update auth_sessions set revoked_at = now() where user_id = %s and revoked_at is null", (user_id,),
            )
        return removed
