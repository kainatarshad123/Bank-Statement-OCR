"""Request and response schemas for Recon authentication."""

from datetime import datetime

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """Credentials submitted when signing in."""

    email: str = Field(
        min_length=3,
        max_length=320,
    )

    password: str = Field(
        min_length=1,
        max_length=256,
    )

    remember_me: bool = False


class RegisterRequest(BaseModel):
    """Information submitted when creating a Recon account."""

    display_name: str = Field(
        min_length=2,
        max_length=120,
    )

    email: str = Field(
        min_length=3,
        max_length=320,
    )

    password: str = Field(
        min_length=8,
        max_length=256,
    )

    remember_me: bool = False


class AuthenticatedUser(BaseModel):
    """Public information about the authenticated user."""

    user_id: str
    email: str
    display_name: str


class LoginResponse(BaseModel):
    """Successful login response."""

    authenticated: bool = True
    user: AuthenticatedUser
    expires_at: datetime


class RegisterResponse(BaseModel):
    """Successful account-creation response."""

    authenticated: bool = True
    user: AuthenticatedUser
    expires_at: datetime


class CurrentUserResponse(BaseModel):
    """Current authenticated-session response."""

    authenticated: bool = True
    user: AuthenticatedUser
    expires_at: datetime


class LogoutResponse(BaseModel):
    """Successful logout response."""

    authenticated: bool = False
    message: str = "Signed out successfully."
