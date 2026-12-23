"""Clip Assassin Configuration Management."""
import os
from pathlib import Path
import platform
import sys

APP_VERSION = "3.0.0"


class Config:
    """Application configuration with environment variable support."""

    APP_VERSION = APP_VERSION

    # Base directories
    BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    FRONTEND_DIR = BASE_DIR / "frontend" / "dist"
    TEMPLATES_DIR = BASE_DIR / "templates"
    PRESETS_DIR = BASE_DIR / "presets"

    # Database
    DB_PATH = os.getenv("CLIP_ASSASSIN_DB_PATH")
    if not DB_PATH:
        app_name = "ClipAssassin"
        if platform.system() == "Windows":
            base = os.environ.get("APPDATA", Path.home())
            data_dir = Path(base) / app_name
        elif platform.system() == "Darwin":
            data_dir = Path.home() / "Library" / "Application Support" / app_name
        else:
            data_dir = Path.home() / f".{app_name.lower()}"
        data_dir.mkdir(parents=True, exist_ok=True)
        DB_PATH = str(data_dir / "settings.db")

    # API Settings
    API_HOST = os.getenv("CLIP_ASSASSIN_HOST", "127.0.0.1")
    API_PORT = int(os.getenv("CLIP_ASSASSIN_PORT", "8000"))
    DEBUG = os.getenv("CLIP_ASSASSIN_DEBUG", "false").lower() == "true"

    # CORS Origins (local Vite dev + packaged desktop localhost origins)
    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv(
            "CLIP_ASSASSIN_CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,http://127.0.0.1:8000",
        ).split(",")
        if origin.strip()
    ]
    CORS_ORIGIN_REGEX = r"^https?://(127\.0\.0\.1|localhost)(:\d+)?$"

    # Logging
    LOG_LEVEL = os.getenv("CLIP_ASSASSIN_LOG_LEVEL", "INFO")
    LOG_FORMAT = os.getenv(
        "CLIP_ASSASSIN_LOG_FORMAT",
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    # Render Settings
    RENDER_TIMEOUT = int(os.getenv("CLIP_ASSASSIN_RENDER_TIMEOUT", "3600"))

    def __repr__(self) -> str:
        return (
            f"Config(APP_VERSION={self.APP_VERSION}, API_HOST={self.API_HOST}, "
            f"API_PORT={self.API_PORT}, DEBUG={self.DEBUG})"
        )


config = Config()
