"""Apply the database schema only through an explicit initialization command."""

from pathlib import Path

import museum_api.infrastructure.database.connection as db


SCHEMA_PATH = Path(__file__).with_name("schema.sql")
AUTH_SCHEMA_PATH = Path(__file__).with_name("auth_schema.sql")
ARTIFACT_IMAGE_SCHEMA_PATH = Path(__file__).with_name("artifact_image_schema.sql")
SOUVENIR_SCHEMA_PATH = Path(__file__).with_name("souvenir_schema.sql")


def load_schema(schema_path=SCHEMA_PATH):
    path = Path(schema_path)
    if not path.is_file():
        raise RuntimeError(f"Khong tim thay database schema: {path}")

    sql_script = path.read_text(encoding="utf-8").strip()
    if not sql_script:
        raise RuntimeError(f"Database schema dang rong: {path}")
    if path == SCHEMA_PATH:
        sql_script += "\n" + load_schema(AUTH_SCHEMA_PATH)
        sql_script += "\n" + load_schema(ARTIFACT_IMAGE_SCHEMA_PATH)
        sql_script += "\n" + load_schema(SOUVENIR_SCHEMA_PATH)
    return sql_script


def initialize_database(schema_path=SCHEMA_PATH):
    """Apply the idempotent schema in one explicit database operation."""

    sql_script = load_schema(schema_path)
    with db.get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(sql_script)
