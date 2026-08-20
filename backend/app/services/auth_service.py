"""Database-backed authentication service for Recon."""

from datetime import UTC, datetime, timedelta
import re
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db.models import AuthSessionRecord, UserRecord
from backend.app.services.auth import (
    generate_session_token,
    hash_password,
    hash_session_token,
    normalize_email,
    verify_password,
)


DEFAULT_SESSION_HOURS = 12
REMEMBER_SESSION_DAYS = 30
PASSWORD_MIN_LENGTH = 8

_EMAIL_PATTERN = re.compile(
    r"^[^\s@]+@[^\s@]+\.[^\s@]+$"
)


def utc_now() -> datetime:
    """Return the current timezone-aware UTC datetime."""

    return datetime.now(UTC)


def ensure_utc(value: datetime) -> datetime:
    """Normalize database datetimes to timezone-aware UTC."""

    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)

    return value.astimezone(UTC)


def validate_email_address(email: str) -> str:
    """Normalize and validate a user email address."""

    normalized_email = normalize_email(email)

    if not normalized_email:
        raise ValueError("Email address cannot be empty.")

    if not _EMAIL_PATTERN.fullmatch(normalized_email):
        raise ValueError("Enter a valid email address.")

    return normalized_email


def validate_password_strength(password: str) -> None:
    """Require a reasonably strong password for new accounts."""

    if len(password) < PASSWORD_MIN_LENGTH:
        raise ValueError(
            "Password must be at least 8 characters long."
        )

    if not any(character.isupper() for character in password):
        raise ValueError(
            "Password must include at least one uppercase letter."
        )

    if not any(character.islower() for character in password):
        raise ValueError(
            "Password must include at least one lowercase letter."
        )

    if not any(character.isdigit() for character in password):
        raise ValueError(
            "Password must include at least one number."
        )

    if not any(
        not character.isalnum() and not character.isspace()
        for character in password
    ):
        raise ValueError(
            "Password must include at least one special character."
        )


def get_user_by_email(
    database: Session,
    email: str,
) -> UserRecord | None:
    """Return a user by normalized email address."""

    normalized_email = normalize_email(email)

    statement = select(UserRecord).where(
        UserRecord.email == normalized_email
    )

    return database.scalar(statement)


def create_user(
    database: Session,
    *,
    email: str,
    password: str,
    display_name: str,
) -> UserRecord:
    """Create a new Recon user with a validated, hashed password."""

    normalized_email = validate_email_address(email)
    validate_password_strength(password)

    normalized_display_name = display_name.strip()

    if len(normalized_display_name) < 2:
        raise ValueError(
            "Display name must contain at least 2 characters."
        )

    if len(normalized_display_name) > 120:
        raise ValueError(
            "Display name cannot exceed 120 characters."
        )

    existing_user = get_user_by_email(
        database,
        normalized_email,
    )

    if existing_user is not None:
        raise ValueError(
            "A user with this email address already exists."
        )

    user = UserRecord(
        user_id=str(uuid4()),
        email=normalized_email,
        display_name=normalized_display_name,
        password_hash=hash_password(password),
        is_active=True,
    )

    database.add(user)
    database.commit()
    database.refresh(user)

    return user


def authenticate_user(
    database: Session,
    *,
    email: str,
    password: str,
) -> UserRecord | None:
    """Verify email and password and return the active user."""

    user = get_user_by_email(
        database,
        email,
    )

    if user is None:
        return None

    if not user.is_active:
        return None

    if not verify_password(
        password,
        user.password_hash,
    ):
        return None

    return user


def create_auth_session(
    database: Session,
    *,
    user: UserRecord,
    remember_me: bool,
) -> tuple[str, AuthSessionRecord]:
    """Create a revocable authenticated session."""

    now = utc_now()

    if remember_me:
        expires_at = now + timedelta(
            days=REMEMBER_SESSION_DAYS
        )
    else:
        expires_at = now + timedelta(
            hours=DEFAULT_SESSION_HOURS
        )

    session_token = generate_session_token()

    session_record = AuthSessionRecord(
        session_id=str(uuid4()),
        user_id=user.user_id,
        token_hash=hash_session_token(
            session_token
        ),
        created_at=now,
        expires_at=expires_at,
        last_used_at=now,
        revoked_at=None,
    )

    database.add(session_record)
    database.commit()
    database.refresh(session_record)

    return session_token, session_record


def get_session(
    database: Session,
    token: str,
) -> AuthSessionRecord | None:
    """Return a currently valid session for a raw token."""

    if not token:
        return None

    token_hash = hash_session_token(token)

    statement = select(
        AuthSessionRecord
    ).where(
        AuthSessionRecord.token_hash
        == token_hash
    )

    session_record = database.scalar(
        statement
    )

    if session_record is None:
        return None

    if session_record.revoked_at is not None:
        return None

    expires_at = ensure_utc(
        session_record.expires_at
    )

    if expires_at <= utc_now():
        return None

    return session_record


def get_authenticated_user(
    database: Session,
    token: str,
) -> tuple[UserRecord, AuthSessionRecord] | None:
    """Resolve an authenticated user from a session token."""

    session_record = get_session(
        database,
        token,
    )

    if session_record is None:
        return None

    user = database.get(
        UserRecord,
        session_record.user_id,
    )

    if user is None or not user.is_active:
        return None

    session_record.last_used_at = utc_now()

    database.add(session_record)
    database.commit()

    return user, session_record


def revoke_auth_session(
    database: Session,
    token: str,
) -> bool:
    """Revoke one authenticated session."""

    if not token:
        return False

    token_hash = hash_session_token(token)

    statement = select(
        AuthSessionRecord
    ).where(
        AuthSessionRecord.token_hash
        == token_hash
    )

    session_record = database.scalar(
        statement
    )

    if session_record is None:
        return False

    if session_record.revoked_at is not None:
        return True

    session_record.revoked_at = utc_now()

    database.add(session_record)
    database.commit()

    return True
