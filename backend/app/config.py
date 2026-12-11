"""Application settings, loaded from environment variables / .env."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(ROOT_DIR / ".env", ".env"), extra="ignore", case_sensitive=False
    )

    APP_NAME: str = "Leo Fitness Studio"
    VERSION: str = "1.0.0"

    DATA_DIR: Path = ROOT_DIR / "data"
    DATABASE_URL: str = ""  # empty -> sqlite file inside DATA_DIR
    BACKUP_DIR: Path = ROOT_DIR / "backups"
    BACKUP_KEEP: int = 30
    USB_BACKUP_MARKER: str = "LEO-BACKUP"
    FRONTEND_DIST: Path = ROOT_DIR / "frontend" / "dist"

    SECRET_KEY: str = "dev-only-insecure-key-change-me-0123456789"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    BCRYPT_ROUNDS: int = 12  # tests lower this for speed

    TIMEZONE: str = "Asia/Kolkata"
    HOST: str = "127.0.0.1"
    PORT: int = 8000
    ENABLE_SCHEDULER: bool = True

    # Online demo build: seeds sample data, shows a demo banner, resets nightly.
    DEMO_MODE: bool = False

    @property
    def database_url(self) -> str:
        if self.DATABASE_URL:
            return self.DATABASE_URL
        return f"sqlite:///{(self.DATA_DIR / 'leo.db').as_posix()}"

    @property
    def photos_dir(self) -> Path:
        return self.DATA_DIR / "photos"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
