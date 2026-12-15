"""Configuration loader for PoE2-Pulse."""

from __future__ import annotations

from dataclasses import dataclass
import os
from dotenv import load_dotenv


@dataclass(frozen=True, slots=True)
class AppConfig:
    """Runtime configuration loaded from environment variables."""

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    league: str = "auto"
    cache_ttl_seconds: int = 900
    user_agent: str = "PoE2-Pulse/0.2.0 (https://github.com/PoE2-Pulse)"


def load_config() -> AppConfig:
    """Load configuration from .env (if present) and environment variables."""
    load_dotenv()

    raw_ttl = os.getenv("CACHE_TTL_SECONDS", "900")
    try:
        cache_ttl = max(60, int(raw_ttl))
    except ValueError:
        cache_ttl = 900

    return AppConfig(
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
        or "gemini-3.5-flash-lite",
        league=os.getenv("POE2_LEAGUE", "auto").strip() or "auto",
        cache_ttl_seconds=cache_ttl,
    )
