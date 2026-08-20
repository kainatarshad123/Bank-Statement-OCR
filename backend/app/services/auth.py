"""Authentication and password security helpers."""

from hashlib import sha256
from secrets import token_urlsafe

from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError


_password_hasher = PasswordHash.recommended()

SESSION_TOKEN_BYTES = 48


def normalize_email(email: str) -> str:
    """Normalize an email address for lookup and storage."""

    return email.strip().lower()


def hash_password(password: str) -> str:
    """Create a secure password hash."""

    if not password:
        raise ValueError("Password cannot be empty.")

    return _password_hasher.hash(password)


def verify_password(
    password: str,
    password_hash: str,
) -> bool:
    """Return whether a password matches its stored hash."""

    if not password or not password_hash:
        return False

    try:
        return _password_hasher.verify(
            password,
            password_hash,
        )
    except UnknownHashError:
        return False


def generate_session_token() -> str:
    """Generate a cryptographically secure session token."""

    return token_urlsafe(SESSION_TOKEN_BYTES)


def hash_session_token(token: str) -> str:
    """Hash a session token before database storage."""

    return sha256(
        token.encode("utf-8")
    ).hexdigest()