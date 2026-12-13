"""
Configuration — Pydantic Settings
"""
from __future__ import annotations

from functools import lru_cache
from typing import List, Union

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # App
    environment: str = "development"
    debug: bool = False
    port: int = 8000

    # CORS
    allowed_origins: List[str] = [
        "http://localhost:3000",
        "https://localhost:3000",
    ]

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def parse_allowed_origins(cls, v: Union[str, List[str]]) -> List[str]:
        """Accept comma-separated string or JSON list from env."""
        if isinstance(v, list):
            return v
        if isinstance(v, str):
            v = v.strip()
            if v.startswith("["):
                import json
                return json.loads(v)
            return [item.strip() for item in v.split(",") if item.strip()]
        return [str(v)]

    # Supabase
    supabase_url: str = "https://hhwljqwvdcjgjbquljye.supabase.co"
    supabase_anon_key: str = (
        "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9"
        ".eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Imhod2xqcXd2ZGNqZ2picXVsanllIiwicm9sZSI6ImFub24iLCJpYXQiOjE3Nzk4ODk5MzQsImV4cCI6MjA5NTQ2NTkzNH0"
        ".-nhlwepr16CenjE9geHakk_3fsYlBBcSgEMHGqdESiY"
    )
    supabase_service_key: str = ""

    # File uploads
    max_file_size_mb: int = 10

    # Tracker checking
    tracker_check_interval_seconds: int = 300
    tracker_check_timeout_seconds: int = 8
    tracker_connect_timeout_seconds: int = 5

    # GeoIP
    geoip_database_path: str = "./GeoLite2-Country.mmdb"

    # Cache TTLs (seconds)
    cache_ttl_metadata: int = 3600        # 1 hour
    cache_ttl_tracker_stats: int = 300    # 5 minutes
    cache_ttl_health: int = 600           # 10 minutes
    cache_ttl_search: int = 300           # 5 minutes

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
