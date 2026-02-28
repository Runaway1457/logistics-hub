"""
Base routing provider interface.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class RoutingResult:
    """Result of a routing calculation."""
    distance_km: float
    duration_sec: int
    provider: str
    from_cache: bool = False
    geometry: Optional[str] = None  # Encoded polyline for visualization


class RoutingProvider(ABC):
    """Abstract base class for routing providers."""

    @abstractmethod
    def get_name(self) -> str:
        """Get provider name."""
        pass

    @abstractmethod
    def calculate_route(
        self,
        from_lat: float,
        from_lon: float,
        to_lat: float,
        to_lon: float
    ) -> RoutingResult:
        """
        Calculate route between two points.
        
        Args:
            from_lat: Origin latitude
            from_lon: Origin longitude
            to_lat: Destination latitude
            to_lon: Destination longitude
            
        Returns:
            RoutingResult with distance and duration
        """
        pass

    @abstractmethod
    def calculate_distance_matrix(
        self,
        locations: list[tuple[float, float]]
    ) -> list[list[RoutingResult]]:
        """
        Calculate distance matrix between all locations.
        
        Args:
            locations: List of (lat, lon) tuples
            
        Returns:
            2D matrix of RoutingResult objects
        """
        pass

    def round_coords(self, lat: float, lon: float, precision: int = 4) -> tuple[float, float]:
        """
        Round coordinates for caching purposes.
        
        Precision 4 = ~11m accuracy, good for reducing cache cardinality.
        """
        return round(lat, precision), round(lon, precision)
