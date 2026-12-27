"""Application settings, read from environment variables or backend/.env.

Every tunable value lives here so that nothing secret or machine-specific is
hard-coded elsewhere. Choices made on the Settings page are stored in the database
instead (services/preferences.py).
"""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    data_dir: Path = BACKEND_DIR / "data"
    database_url: str = ""  # empty = SQLite file inside data_dir

    max_upload_mb: int = Field(default=50, ge=1)
    max_files_per_upload: int = Field(default=10, ge=1)
    max_pages_per_document: int = Field(default=2000, ge=1)
    max_uncompressed_mb: int = Field(default=300, ge=1)  # zip-bomb limit for DOCX/PPTX

    ocr_enabled: bool = True
    ocr_language: str = "eng"
    tesseract_cmd: str = ""  # full path, only needed when tesseract is not on PATH

    # SecretStr prints as ***, so a key cannot end up in a log by accident.
    anthropic_api_key: SecretStr = SecretStr("")
    openai_api_key: SecretStr = SecretStr("")
    # Any server that speaks OpenAI's chat format, for example Ollama on this computer.
    compatible_base_url: str = ""
    compatible_api_key: SecretStr = SecretStr("")

    model_dir: Path | None = None  # the embedding model; empty = data_dir/models

    # Comma-separated. Browser origins and Host headers this API accepts.
    allowed_origins: str = "http://localhost:4200,http://127.0.0.1:4200"
    allowed_hosts: str = "localhost,127.0.0.1"

    log_level: str = "INFO"

    @property
    def upload_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def resolved_model_dir(self) -> Path:
        return self.model_dir or self.data_dir / "models"

    @property
    def vector_dir(self) -> Path:
        return self.data_dir / "vectors"

    @property
    def resolved_database_url(self) -> str:
        return self.database_url or f"sqlite:///{(self.data_dir / 'app.db').as_posix()}"

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def hosts(self) -> list[str]:
        return [h.strip() for h in self.allowed_hosts.split(",") if h.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
