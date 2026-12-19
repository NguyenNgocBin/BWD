"""Initialize or update the PostgreSQL schema explicitly."""

import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[1]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

from museum_api.infrastructure.database.bootstrap import AUTH_SCHEMA_PATH, initialize_database


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--auth-only", action="store_true", help="Update an existing users database.")
    parser.add_argument(
        "--seed-souvenirs",
        action="store_true",
        help="Seed sample souvenir products from scripts/seed_souvenirs.sql after applying the schema.",
    )
    args = parser.parse_args()
    load_dotenv(BASE_DIR / ".env")
    if args.auth_only:
        initialize_database(AUTH_SCHEMA_PATH)
    else:
        initialize_database()
        if args.seed_souvenirs:
            initialize_database(Path(__file__).with_name("seed_souvenirs.sql"))
    print("Khởi tạo database thành công.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"Khởi tạo database thất bại: {error}", file=sys.stderr)
        raise SystemExit(1)
