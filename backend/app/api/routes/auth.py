"""Authentication API routes for Recon."""

from fastapi import (
    APIRouter,
    Cookie,
    Depends,
    HTTPException,
    Response,
    status,
)
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.db.database import get_database_session
from backend.app.schemas.auth import (
    AuthenticatedUser,
    CurrentUserResponse,
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    RegisterRequest,
    RegisterResponse,
)
from backend.app.services.auth_service import (
    REMEMBER_SESSION_DAYS,
    authenticate_user,
    create_auth_session,
    create_user,
    get_authenticated_user,
    get_user_by_email,
    revoke_auth_session,
)


router = APIRouter(
    prefix="/auth",
    tags=["authentication"],
)

settings = get_settings()

SESSION_COOKIE_NAME = "recon_session"


def _public_user(user: object) -> AuthenticatedUser:
    """Convert a database user into its public API representation."""

    return AuthenticatedUser(
        user_id=user.user_id,
        email=user.email,
        display_name=user.display_name,
    )


def _set_session_cookie(
    response: Response,
    *,
    session_token: str,
    remember_me: bool,
) -> None:
    """Attach the HttpOnly Recon session cookie."""

    cookie_options: dict[str, object] = {
        "key": SESSION_COOKIE_NAME,
        "value": session_token,
        "httponly": True,
        "secure": not settings.debug,
        "samesite": "lax",
        "path": "/",
    }

    if remember_me:
        cookie_options["max_age"] = (
            REMEMBER_SESSION_DAYS
            * 24
            * 60
            * 60
        )

    response.set_cookie(
        **cookie_options,
    )


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    credentials: RegisterRequest,
    response: Response,
    database: Session = Depends(
        get_database_session
    ),
) -> RegisterResponse:
    """Create a Recon account and authenticate it immediately."""

    if get_user_by_email(
        database,
        credentials.email,
    ) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    try:
        user = create_user(
            database,
            email=credentials.email,
            password=credentials.password,
            display_name=credentials.display_name,
        )
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error

    session_token, session_record = create_auth_session(
        database,
        user=user,
        remember_me=credentials.remember_me,
    )

    _set_session_cookie(
        response,
        session_token=session_token,
        remember_me=credentials.remember_me,
    )

    return RegisterResponse(
        authenticated=True,
        user=_public_user(user),
        expires_at=session_record.expires_at,
    )


@router.post(
    "/login",
    response_model=LoginResponse,
)
def login(
    credentials: LoginRequest,
    response: Response,
    database: Session = Depends(
        get_database_session
    ),
) -> LoginResponse:
    """Authenticate a user and create a secure session."""

    user = authenticate_user(
        database,
        email=credentials.email,
        password=credentials.password,
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
        )

    session_token, session_record = (
        create_auth_session(
            database,
            user=user,
            remember_me=credentials.remember_me,
        )
    )

    _set_session_cookie(
        response,
        session_token=session_token,
        remember_me=credentials.remember_me,
    )

    return LoginResponse(
        authenticated=True,
        user=_public_user(user),
        expires_at=session_record.expires_at,
    )


@router.get(
    "/me",
    response_model=CurrentUserResponse,
)
def get_current_user(
    recon_session: str | None = Cookie(
        default=None,
        alias=SESSION_COOKIE_NAME,
    ),
    database: Session = Depends(
        get_database_session
    ),
) -> CurrentUserResponse:
    """Return the user associated with the active session."""

    if not recon_session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    authenticated = get_authenticated_user(
        database,
        recon_session,
    )

    if authenticated is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    user, session_record = authenticated

    return CurrentUserResponse(
        authenticated=True,
        user=_public_user(user),
        expires_at=session_record.expires_at,
    )


@router.post(
    "/logout",
    response_model=LogoutResponse,
)
def logout(
    response: Response,
    recon_session: str | None = Cookie(
        default=None,
        alias=SESSION_COOKIE_NAME,
    ),
    database: Session = Depends(
        get_database_session
    ),
) -> LogoutResponse:
    """Revoke the active session and remove its cookie."""

    if recon_session:
        revoke_auth_session(
            database,
            recon_session,
        )

    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
        secure=not settings.debug,
    )

    return LogoutResponse()
