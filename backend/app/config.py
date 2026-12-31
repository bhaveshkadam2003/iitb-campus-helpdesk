"""Environment configuration for the Campus Helpdesk Python API."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Load `.env` from backend/.env first, falling back to repo root `.env`.
_BACKEND_DIR = Path(__file__).resolve().parent.parent
_ROOT_DIR = _BACKEND_DIR.parent
load_dotenv(_ROOT_DIR / ".env", override=False)
load_dotenv(_BACKEND_DIR / ".env", override=False)


def _split_origins(raw: str) -> list[str]:
    origins = [item.strip().rstrip("/") for item in raw.split(",") if item.strip()]
    return origins or ["http://localhost:5173", "http://127.0.0.1:5173"]


@dataclass(frozen=True)
class Settings:
    frappe_url: str
    frappe_site_host: str | None
    frappe_api_key: str
    frappe_api_secret: str
    frappe_timeout_seconds: float
    cors_origins: list[str]

    @property
    def is_frappe_configured(self) -> bool:
        return bool(
            self.frappe_url
            and self.frappe_api_key
            and self.frappe_api_secret
            and self.frappe_api_key != "your_frappe_api_key_here"
            and self.frappe_api_secret != "your_frappe_api_secret_here"
        )


def get_settings() -> Settings:
    site_host = os.getenv("FRAPPE_SITE_HOST", "").strip() or None
    timeout_raw = os.getenv("FRAPPE_TIMEOUT_SECONDS", "15").strip()
    try:
        timeout = max(2.0, float(timeout_raw))
    except ValueError:
        timeout = 15.0

    return Settings(
        frappe_url=os.getenv("FRAPPE_URL", "http://localhost:8000").strip().rstrip("/"),
        frappe_site_host=site_host,
        frappe_api_key=os.getenv("FRAPPE_API_KEY", "").strip(),
        frappe_api_secret=os.getenv("FRAPPE_API_SECRET", "").strip(),
        frappe_timeout_seconds=timeout,
        cors_origins=_split_origins(
            os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
        ),
    )
