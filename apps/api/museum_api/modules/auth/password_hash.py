import bcrypt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError


_hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
_dummy_hash = _hasher.hash("dummy-password-for-unknown-account")


# Bam mat khau bang bcrypt truoc khi luu vao database.
def hash_password(password):
    return _hasher.hash(password)


# So sanh mat khau nguoi dung nhap voi password hash trong database.
def check_password(password, password_hash):
    try:
        if password_hash and password_hash.startswith(("$2a$", "$2b$", "$2y$")):
            return bcrypt.checkpw(password.encode("utf-8")[:72], password_hash.encode("ascii"))
        valid = _hasher.verify(password_hash or _dummy_hash, password)
        return bool(password_hash) and valid
    except (InvalidHashError, VerificationError, ValueError):
        return False


def needs_upgrade(password_hash, password):
    if password_hash.startswith(("$2a$", "$2b$", "$2y$")):
        # At the bcrypt boundary, an older verifier may have truncated a longer original password.
        return len(password.encode("utf-8")) < 72
    return _hasher.check_needs_rehash(password_hash)
