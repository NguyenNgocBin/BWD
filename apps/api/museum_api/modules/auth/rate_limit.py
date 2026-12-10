import time
from datetime import datetime, timezone

from museum_api.infrastructure.database import connection as db

from .tokens import token_hash


def consume_attempt(action, actor, limit, window_seconds):
    now = int(time.time())
    bucket = now // window_seconds
    end = (bucket + 1) * window_seconds
    with db.get_connection() as connection, connection.cursor() as cursor:
        cursor.execute("delete from auth_rate_windows where expires_at <= now()")
        cursor.execute(
            """
            insert into auth_rate_windows (action, actor, bucket, hits, expires_at)
            values (%s, %s, %s, 1, %s)
            on conflict (action, actor, bucket) do update
            set hits = auth_rate_windows.hits + 1
            where auth_rate_windows.hits < %s
            returning hits
            """,
            (action, token_hash(actor), bucket, datetime.fromtimestamp(end, timezone.utc), limit),
        )
        return None if cursor.fetchone() else max(1, end - now)
