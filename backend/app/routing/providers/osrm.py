"""
OSRM-based routing provider.

Uses Open Source Routing Machine for real road distances and times.
Falls back to Haversine if OSRM is unavailable.
"""
import httpx
from typing import Optional

from app.core.config import settings
from app.core.logging import get_logger
from app.routing.providers.base import RoutingProvider, RoutingResult
from app.routing.providers.haversine import HaversineProvider

logger = get_logger(__name__)


class OSRMProvider(RoutingProvider):
    """
    OSRM routing provider for real road distances.
    
    Requires OSRM server running (Docker service).
    Falls back to Haversine if unavailable.
    """

    def __init__(
        self,
        osrm_url: Optional[str] = None,
        timeout: float = 5.0,
        fallback_to_haversine: bool = True
    ):
        """
        Initialize OSRM provider.
        
        Args:
            osrm_url: URL of OSRM server
            timeout: Request timeout in seconds
            fallback_to_haversine: Whether to fallback if OSRM fails
        """
        self.osrm_url = (osrm_url or settings.osrm_url).rstrip("/")
        self.timeout = timeout
        self.fallback_to_haversine = fallback_to_haversine
        self._haversine = HaversineProvider() if fallback_to_haversine else None
        self._available: Optional[bool] = None

    def get_name(self) -> str:
        return "osrm"

    def is_available(self) -> bool:
        """Check if OSRM server is available."""
        if self._available is not None:
            return self._available

        try:
            # Use a simple route request to check availability
            # OSRM doesn't have a /health endpoint, so we test with a dummy route
            with httpx.Client(timeout=2.0) as client:
                # Test with a simple route: 0,0 to 0,0
                response = client.get(f"{self.osrm_url}/route/v1/driving/0,0;0,0")
                # OSRM returns 200 for valid route requests
                self._available = response.status_code == 200
        except Exception as e:
            logger.warning(f"OSRM not available: {e}")
            self._available = False

        return self._available

    def calculate_route(
        self,
        from_lat: float,
        from_lon: float,
        to_lat: float,
        to_lon: float
    ) -> RoutingResult:
        """Calculate route using OSRM or fallback."""
        if not self.is_available():
            if self._haversine:
                result = self._haversine.calculate_route(
                    from_lat, from_lon, to_lat, to_lon
                )
                result.provider = f"osrm_fallback_haversine"
                return result
            raise RuntimeError("OSRM unavailable and fallback disabled")

        try:
            # OSRM expects lon,lat format
            coord_str = f"{from_lon},{from_lat};{to_lon},{to_lat}"
            url = f"{self.osrm_url}/route/v1/driving/{coord_str}"
            
            params = {
                "overview": "simplified",
                "annotations": "false"
            }

            with httpx.Client(timeout=self.timeout) as client:
                response = client.get(url, params=params)
                response.raise_for_status()
                data = response.json()

            if data.get("code") != "Ok":
                raise ValueError(f"OSRM error: {data.get('message', 'Unknown')}")

            route = data["routes"][0]
            distance_km = route["distance"] / 1000  # meters to km
            duration_sec = int(route["duration"])
            geometry = route.get("geometry")

            return RoutingResult(
                distance_km=round(distance_km, 4),
                duration_sec=duration_sec,
                provider=self.get_name(),
                from_cache=False,
                geometry=geometry
            )

        except Exception as e:
            logger.warning(f"OSRM request failed: {e}")
            
            if self._haversine:
                result = self._haversine.calculate_route(
                    from_lat, from_lon, to_lat, to_lon
                )
                result.provider = f"osrm_fallback_haversine"
                return result
            
            raise

    def calculate_distance_matrix(
        self,
        locations: list[tuple[float, float]]
    ) -> list[list[RoutingResult]]:
        """Calculate distance matrix using OSRM table endpoint."""
        n = len(locations)
        
        if not self.is_available():
            if self._haversine:
                return self._haversine.calculate_distance_matrix(locations)
            raise RuntimeError("OSRM unavailable and fallback disabled")

        try:
            # Build coordinate string
            coords = ";".join(f"{lon},{lat}" for lat, lon in locations)
            url = f"{self.osrm_url}/table/v1/driving/{coords}"
            
            params = {
                "annotations": "duration,distance"
            }

            with httpx.Client(timeout=self.timeout * 2) as client:
                response = client.get(url, params=params)
                response.raise_for_status()
                data = response.json()

            if data.get("code") != "Ok":
                raise ValueError(f"OSRM table error: {data.get('message')}")

            distances = data.get("distances", [])  # meters
            durations = data.get("durations", [])  # seconds

            matrix = []
            for i in range(n):
                row = []
                for j in range(n):
                    if distances and durations:
                        distance_km = distances[i][j] / 1000 if distances[i] else 0
                        duration_sec = int(durations[i][j]) if durations[i] else 0
                    else:
                        distance_km = 0
                        duration_sec = 0

                    row.append(RoutingResult(
                        distance_km=round(distance_km, 4),
                        duration_sec=duration_sec,
                        provider=self.get_name(),
                        from_cache=False
                    ))
                matrix.append(row)

            return matrix

        except Exception as e:
            logger.warning(f"OSRM table request failed: {e}")
            
            if self._haversine:
                return self._haversine.calculate_distance_matrix(locations)
            
            raise

    def reset_availability(self):
        """Reset availability check (useful after server restart)."""
        self._available = None
