"""
DistanceCache model for caching routing results.
"""
from datetime import datetime
from typing import Optional
from uuid import uuid4

from sqlalchemy import DateTime, Float, Integer, String, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.types import GUID


class DistanceCache(Base):
    """
    Cache for distance/duration calculations.
    
    Stores computed routes to avoid repeated expensive API calls.
    """

    __tablename__ = "distance_cache"

    id: Mapped[GUID] = mapped_column(
        GUID(),
        primary_key=True,
        default=uuid4
    )
    # Rounded coordinates for cache key (precision 4 = ~11m)
    from_lat: Mapped[float] = mapped_column(Float, nullable=False)
    from_lon: Mapped[float] = mapped_column(Float, nullable=False)
    to_lat: Mapped[float] = mapped_column(Float, nullable=False)
    to_lon: Mapped[float] = mapped_column(Float, nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    duration_sec: Mapped[int] = mapped_column(Integer, nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    geometry: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    # Composite index for fast lookups
    __table_args__ = (
        Index('ix_distance_cache_route', 'from_lat', 'from_lon', 'to_lat', 'to_lon'),
    )

    def __repr__(self) -> str:
        return f"<DistanceCache {self.from_lat},{self.from_lon} -> {self.to_lat},{self.to_lon}: {self.distance_km:.2f}km>"
