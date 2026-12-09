import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_ph = PasswordHasher()
TOKENS: dict[str, int] = {}


def hash_pw(password: str) -> str:
    return _ph.hash(password)


def check_pw(hashed: str, password: str) -> bool:
    try:
        return _ph.verify(hashed, password)
    except VerifyMismatchError:
        return False


def new_token(user_id: int) -> str:
    t = secrets.token_urlsafe(32)
    TOKENS[t] = user_id
    return t
