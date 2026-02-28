"""
Application configuration using Pydantic Settings.
"""
from functools import lru_cache
from typing import Optional
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Database
    database_url: str = "postgresql://logistics:logistics123@localhost:5432/logistics_hub"

    # Security
    secret_key: str = "your-secret-key-change-in-production-min-32-chars"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440  # 24 hours

    # Logging
    log_level: str = "INFO"

    # Optimization
    enable_ortools: bool = False
    avg_speed_kmh: float = 25.0
    cost_per_km_moto: float = 0.50
    cost_per_km_van: float = 0.80
    hub_lat: float = -23.5505  # São Paulo default
    hub_lon: float = -46.6333
    reoptimize_threshold: float = 0.15  # 15% improvement required

    # Orchestration (V2)
    orchestration_enabled: bool = False
    orchestration_interval_sec: int = 120
    reopt_min_gain_pct: float = 5.0  # 5% minimum gain to reoptimize
    late_penalty_per_min: float = 1.0  # Cost penalty per minute late
    service_time_min_default: int = 2

    # Routing providers (V2)
    osrm_enabled: bool = False
    osrm_url: str = "http://osrm:5000"
    distance_cache_ttl_hours: int = 24

    # Ingestion (V2)
    dedup_window_minutes: int = 10

    # Cost calculation (V2)
    vehicle_cost_per_km_default: float = 0.50

    # Application
    app_name: str = "HUB de Logística Inteligente"
    app_version: str = "2.0.0"
    debug: bool = False

    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()
