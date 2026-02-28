"""
Haversine-based routing provider.

Uses straight-line distance with average speed for time estimation.
This is the default fallback when no real routing service is available.
"""
import math
from typing import Optional

from app.routing.providers.base import RoutingProvider, RoutingResult
from app.core.config import settings


class HaversineProvider(RoutingProvider):
    """
    Simple routing provider using Haversine formula.
    
    Calculates straight-line distance and estimates duration
    based on average speed.
    """

    def __init__(self, avg_speed_kmh: Optional[float] = None):
        """
        Initialize Haversine provider.
        
        Args:
            avg_speed_kmh: Average speed for time calculations
        """
        self.avg_speed_kmh = avg_speed_kmh or settings.avg_speed_kmh

    def get_name(self) -> str:
        return "haversine"

    def calculate_route(
        self,
        from_lat: float,
        from_lon: float,
        to_lat: float,
        to_lon: float
    ) -> RoutingResult:
        """Calculate straight-line distance and estimated time."""
        distance_km = self._haversine(from_lat, from_lon, to_lat, to_lon)
        duration_sec = self._estimate_duration(distance_km)

        return RoutingResult(
            distance_km=round(distance_km, 4),
            duration_sec=duration_sec,
            provider=self.get_name(),
            from_cache=False
        )

    def calculate_distance_matrix(
        self,
        locations: list[tuple[float, float]]
    ) -> list[list[RoutingResult]]:
        """Calculate distance matrix using Haversine."""
        n = len(locations)
        matrix = [[None] * n for _ in range(n)]

        for i in range(n):
            for j in range(n):
                if i == j:
                    matrix[i][j] = RoutingResult(
                        distance_km=0.0,
                        duration_sec=0,
                        provider=self.get_name()
                    )
                else:
                    matrix[i][j] = self.calculate_route(
                        locations[i][0], locations[i][1],
                        locations[j][0], locations[j][1]
                    )

        return matrix

    def _haversine(
        self,
        lat1: float,
        lon1: float,
        lat2: float,
        lon2: float
    ) -> float:
        """
        Calculate the great-circle distance between two points.
        
        Args:
            lat1, lon1: First point coordinates
            lat2, lon2: Second point coordinates
            
        Returns:
            Distance in kilometers
        """
        R = 6371.0  # Earth's radius in km

        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        delta_lat = math.radians(lat2 - lat1)
        delta_lon = math.radians(lon2 - lon1)

        a = math.sin(delta_lat / 2) ** 2 + \
            math.cos(lat1_rad) * math.cos(lat2_rad) * \
            math.sin(delta_lon / 2) ** 2

        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

        return R * c

    def _estimate_duration(self, distance_km: float) -> int:
        """
        Estimate travel duration based on distance and average speed.
        
        Args:
            distance_km: Distance in kilometers
            
        Returns:
            Estimated duration in seconds
        """
        hours = distance_km / self.avg_speed_kmh
        return int(hours * 3600)


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Convenience function for Haversine distance.
    
    Args:
        lat1, lon1: First point coordinates
        lat2, lon2: Second point coordinates
        
    Returns:
        Distance in kilometers
    """
    provider = HaversineProvider()
    return provider._haversine(lat1, lon1, lat2, lon2)


def calculate_travel_time(distance_km: float, avg_speed_kmh: float = None) -> int:
    """
    Calculate travel time in seconds.
    
    Args:
        distance_km: Distance in kilometers
        avg_speed_kmh: Average speed (uses setting if not provided)
        
    Returns:
        Travel time in seconds
    """
    speed = avg_speed_kmh or settings.avg_speed_kmh
    return int((distance_km / speed) * 3600)
