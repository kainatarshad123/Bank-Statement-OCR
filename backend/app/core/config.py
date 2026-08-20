"""Application configuration for the Bank Statement OCR API."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-based application settings."""

    app_name: str = Field(
        default="Bank Statement OCR API",
        validation_alias="APP_NAME",
    )
    service_name: str = Field(
        default="bank-statement-ocr-api",
        validation_alias="SERVICE_NAME",
    )
    version: str = Field(
        default="0.1.0",
        validation_alias="APP_VERSION",
    )
    environment: str = Field(
        default="development",
        validation_alias="APP_ENVIRONMENT",
    )
    debug: bool = Field(
        default=False,
        validation_alias="APP_DEBUG",
    )
    api_prefix: str = Field(
        default="/api",
        validation_alias="API_PREFIX",
    )
    allowed_origins: str = Field(
        default=(
            "http://localhost:3000,"
            "http://127.0.0.1:3000,"
            "http://localhost:3001,"
            "http://127.0.0.1:3001"
        ),
        validation_alias="ALLOWED_ORIGINS",
    )
    upload_directory: Path = Field(
        default=Path("backend/storage/uploads"),
        validation_alias="UPLOAD_DIRECTORY",
    )
    generated_directory: Path = Field(
        default=Path("backend/storage/generated"),
        validation_alias="GENERATED_DIRECTORY",
    )
    max_upload_size_bytes: int = Field(
        default=15 * 1024 * 1024,
        validation_alias="MAX_UPLOAD_SIZE_BYTES",
    )
    allowed_pdf_mime_types: str = Field(
        default="application/pdf,application/x-pdf",
        validation_alias="ALLOWED_PDF_MIME_TYPES",
    )
    allowed_image_mime_types: str = Field(
        default="image/jpeg,image/png",
        validation_alias="ALLOWED_IMAGE_MIME_TYPES",
    )
    allowed_image_extensions: str = Field(
        default=".jpg,.jpeg,.png",
        validation_alias="ALLOWED_IMAGE_EXTENSIONS",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        populate_by_name=True,
    )

    @property
    def cors_origins(self) -> list[str]:
        """Return validated CORS origins as a list."""

        return [
            origin.strip()
            for origin in self.allowed_origins.split(",")
            if origin.strip()
        ]

    @property
    def pdf_mime_types(self) -> set[str]:
        """Return accepted PDF MIME types."""

        return {
            mime_type.strip().lower()
            for mime_type in self.allowed_pdf_mime_types.split(",")
            if mime_type.strip()
        }

    @property
    def image_mime_types(self) -> set[str]:
        """Return accepted statement-image MIME types."""

        return {
            mime_type.strip().lower()
            for mime_type in self.allowed_image_mime_types.split(",")
            if mime_type.strip()
        }

    @property
    def image_extensions(self) -> set[str]:
        """Return accepted statement-image file extensions."""

        extensions: set[str] = set()

        for extension in self.allowed_image_extensions.split(","):
            normalized = extension.strip().lower()

            if not normalized:
                continue

            if not normalized.startswith("."):
                normalized = f".{normalized}"

            extensions.add(normalized)

        return extensions

    @property
    def statement_extensions(self) -> set[str]:
        """Return all accepted bank-statement file extensions."""

        return {".pdf", *self.image_extensions}

    @property
    def statement_mime_types(self) -> set[str]:
        """Return all accepted bank-statement MIME types."""

        return {
            *self.pdf_mime_types,
            *self.image_mime_types,
        }

    def ensure_storage_directories(self) -> None:
        """Create required storage directories when they do not exist."""

        self.upload_directory.mkdir(parents=True, exist_ok=True)
        self.generated_directory.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """Return a cached application settings instance."""

    return Settings()
