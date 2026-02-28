"""
Routing cache service for storing and retrieving distance calculations.
"""
from datetime import datetime, timedelta
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.core.config import settings
from app.core.logging import get_logger
from app.models.routing import DistanceCache
from app.routing.providers.base import RoutingResult
from app.routing.providers.factory import get_routing_provider

logger = get_logger(__name__)


class RoutingCacheService:
    """Service for cached routing calculations."""

    def __init__(self, db: Session):
        self.db = db
        self._provider = None

    @property
    def provider(self):
        """Lazy-load provider."""
        if self._provider is None:
            self._provider = get_routing_provider()
        return self._provider

    def get_cached_route(
        self,
        from_lat: float,
        from_lon: float,
        to_lat: float,
        to_lon: float
    ) -> Optional[RoutingResult]:
        """
        Get cached route if available and not expired.
        
        Args:
            from_lat, from_lon: Origin coordinates
            to_lat, to_lon: Destination coordinates
            
        Returns:
            Cached RoutingResult or None
        """
        # Round coordinates for cache lookup
        from_lat_r, from_lon_r = self.provider.round_coords(from_lat, from_lon)
        to_lat_r, to_lon_r = self.provider.round_coords(to_lat, to_lon)

        cached = self.db.query(DistanceCache).filter(
            and_(
                DistanceCache.from_lat == from_lat_r,
                DistanceCache.from_lon == from_lon_r,
                DistanceCache.to_lat == to_lat_r,
                DistanceCache.to_lon == to_lon_r,
                (DistanceCache.expires_at == None) | 
                (DistanceCache.expires_at > datetime.utcnow())
            )
        ).first()

        if cached:
            return RoutingResult(
                distance_km=cached.distance_km,
                duration_sec=cached.duration_sec,
                provider=cached.provider,
                from_cache=True,
                geometry=cached.geometry
            )

        return None

    def cache_route(
        self,
        from_lat: float,
        from_lon: float,
        to_lat: float,
        to_lon: float,
        result: RoutingResult,
        ttl_hours: Optional[int] = None
    ) -> DistanceCache:
        """
        Store route result in cache.
        
        Args:
            from_lat, from_lon: Origin coordinates
            to_lat, to_lon: Destination coordinates
            result: RoutingResult to cache
            ttl_hours: Time-to-live in hours (uses setting if not provided)
            
        Returns:
            Created DistanceCache entry
        """
        ttl = ttl_hours or settings.distance_cache_ttl_hours
        
        # Round coordinates
        from_lat_r, from_lon_r = self.provider.round_coords(from_lat, from_lon)
        to_lat_r, to_lon_r = self.provider.round_coords(to_lat, to_lon)

        cached = DistanceCache(
            from_lat=from_lat_r,
            from_lon=from_lon_r,
            to_lat=to_lat_r,
            to_lon=to_lon_r,
            distance_km=result.distance_km,
            duration_sec=result.duration_sec,
            provider=result.provider,
            geometry=result.geometry,
            expires_at=datetime.utcnow() + timedelta(hours=ttl)
        )

        self.db.add(cached)
        self.db.commit()

        logger.debug(
            f"Cached route: {from_lat_r},{from_lon_r} -> {to_lat_r},{to_lon_r} = {result.distance_km:.2f}km"
        )

        return cached

    def calculate_route(
        self,
        from_lat: float,
        from_lon: float,
        to_lat: float,
        to_lon: float,
        use_cache: bool = True
    ) -> RoutingResult:
        """
        Calculate route with caching.
        
        Args:
            from_lat, from_lon: Origin coordinates
            to_lat, to_lon: Destination coordinates
            use_cache: Whether to use cache
            
        Returns:
            RoutingResult with distance and duration
        """
        # Check cache first
        if use_cache:
            cached = self.get_cached_route(from_lat, from_lon, to_lat, to_lon)
            if cached:
                return cached

        # Calculate new route
        result = self.provider.calculate_route(from_lat, from_lon, to_lat, to_lon)

        # Cache result
        if use_cache:
            self.cache_route(from_lat, from_lon, to_lat, to_lon, result)

        return result

    def calculate_distance_matrix(
        self,
        locations: list[tuple[float, float]],
        use_cache: bool = True
    ) -> list[list[RoutingResult]]:
        """
        Calculate distance matrix with caching.
        
        Args:
            locations: List of (lat, lon) tuples
            use_cache: Whether to use cache
            
        Returns:
            2D matrix of RoutingResult objects
        """
        n = len(locations)
        matrix = [[None] * n for _ in range(n)]

        # Check cache for all pairs
        uncached_pairs = []
        
        if use_cache:
            for i in range(n):
                for j in range(n):
                    if i != j:
                        cached = self.get_cached_route(
                            locations[i][0], locations[i][1],
                            locations[j][0], locations[j][1]
                        )
                        if cached:
                            matrix[i][j] = cached
                        else:
                            uncached_pairs.append((i, j))
                    else:
                        matrix[i][j] = RoutingResult(
                            distance_km=0.0,
                            duration_sec=0,
                            provider=self.provider.get_name()
                        )
        else:
            uncached_pairs = [(i, j) for i in range(n) for j in range(n) if i != j]

        # If we have uncached pairs, use provider's matrix calculation
        if uncached_pairs:
            provider_matrix = self.provider.calculate_distance_matrix(locations)
            
            for i in range(n):
                for j in range(n):
                    if matrix[i][j] is None or not matrix[i][j].from_cache:
                        result = provider_matrix[i][j]
                        matrix[i][j] = result
                        
                        # Cache individual routes
                        if use_cache and i != j:
                            self.cache_route(
                                locations[i][0], locations[i][1],
                                locations[j][0], locations[j][1],
                                result
                            )

        return matrix

    def clear_expired_cache(self) -> int:
        """
        Remove expired cache entries.
        
        Returns:
            Number of entries removed
        """
        expired = self.db.query(DistanceCache).filter(
            DistanceCache.expires_at < datetime.utcnow()
        ).delete()
        
        self.db.commit()
        
        if expired > 0:
            logger.info(f"Cleared {expired} expired cache entries")
        
        return expired

    def get_cache_stats(self) -> dict:
        """Get cache statistics."""
        total = self.db.query(DistanceCache).count()
        expired = self.db.query(DistanceCache).filter(
            DistanceCache.expires_at < datetime.utcnow()
        ).count()
        
        return {
            "total_entries": total,
            "expired_entries": expired,
            "active_entries": total - expired
        }
