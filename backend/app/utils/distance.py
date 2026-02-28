"""
Distance and time calculation utilities.
"""
import math
from typing import Optional, Tuple

from app.core.config import settings


def haversine_distance(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float
) -> float:
    """
    Calculate the great-circle distance between two points
    on the Earth using the Haversine formula.

    Args:
        lat1: Latitude of point 1 in degrees
        lon1: Longitude of point 1 in degrees
        lat2: Latitude of point 2 in degrees
        lon2: Longitude of point 2 in degrees

    Returns:
        Distance in kilometers
    """
    # Convert to radians
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)

    # Haversine formula
    a = (
        math.sin(delta_lat / 2) ** 2 +
        math.cos(lat1_rad) * math.cos(lat2_rad) *
        math.sin(delta_lon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    # Earth's radius in kilometers
    R = 6371.0

    return R * c


def calculate_travel_time(
    distance_km: float,
    speed_kmh: Optional[float] = None
) -> float:
    """
    Calculate travel time based on distance and average speed.

    Args:
        distance_km: Distance in kilometers
        speed_kmh: Average speed in km/h (defaults to config value)

    Returns:
        Travel time in seconds
    """
    if speed_kmh is None:
        speed_kmh = settings.avg_speed_kmh

    if speed_kmh <= 0:
        raise ValueError("Speed must be greater than 0")

    # Time = Distance / Speed, convert hours to seconds
    hours = distance_km / speed_kmh
    return hours * 3600


def calculate_eta(
    current_lat: float,
    current_lon: float,
    target_lat: float,
    target_lon: float,
    speed_kmh: Optional[float] = None
) -> Tuple[float, float]:
    """
    Calculate ETA from current position to target.

    Args:
        current_lat: Current latitude
        current_lon: Current longitude
        target_lat: Target latitude
        target_lon: Target longitude
        speed_kmh: Average speed in km/h

    Returns:
        Tuple of (distance_km, time_seconds)
    """
    distance = haversine_distance(current_lat, current_lon, target_lat, target_lon)
    time = calculate_travel_time(distance, speed_kmh)

    return distance, time


def get_bounding_box(
    center_lat: float,
    center_lon: float,
    radius_km: float
) -> Tuple[float, float, float, float]:
    """
    Get bounding box coordinates for a given center and radius.

    Args:
        center_lat: Center latitude
        center_lon: Center longitude
        radius_km: Radius in kilometers

    Returns:
        Tuple of (min_lat, min_lon, max_lat, max_lon)
    """
    # Approximate degrees per km at this latitude
    lat_deg_per_km = 1 / 111.0  # ~111 km per degree latitude
    lon_deg_per_km = 1 / (111.0 * math.cos(math.radians(center_lat)))

    min_lat = center_lat - (radius_km * lat_deg_per_km)
    max_lat = center_lat + (radius_km * lat_deg_per_km)
    min_lon = center_lon - (radius_km * lon_deg_per_km)
    max_lon = center_lon + (radius_km * lon_deg_per_km)

    return min_lat, min_lon, max_lat, max_lon


def generate_random_point(
    center_lat: float,
    center_lon: float,
    radius_km: float
) -> Tuple[float, float]:
    """
    Generate a random point within a radius of a center point.

    Args:
        center_lat: Center latitude
        center_lon: Center longitude
        radius_km: Maximum radius in kilometers

    Returns:
        Tuple of (latitude, longitude)
    """
    import random

    # Random angle and distance
    angle = random.uniform(0, 2 * math.pi)
    distance = random.uniform(0, radius_km)

    # Convert to degrees
    lat_deg_per_km = 1 / 111.0
    lon_deg_per_km = 1 / (111.0 * math.cos(math.radians(center_lat)))

    # Calculate new position
    delta_lat = distance * math.cos(angle) * lat_deg_per_km
    delta_lon = distance * math.sin(angle) * lon_deg_per_km

    new_lat = center_lat + delta_lat
    new_lon = center_lon + delta_lon

    return new_lat, new_lon


class DistanceMatrix:
    """
    Pre-computed distance matrix for optimization.
    """

    def __init__(self, points: list[Tuple[float, float]]):
        """
        Initialize distance matrix for a list of points.

        Args:
            points: List of (lat, lon) tuples
        """
        self.points = points
        self.n = len(points)
        self._matrix = self._compute_matrix()

    def _compute_matrix(self) -> list[list[float]]:
        """Compute the distance matrix."""
        matrix = [[0.0] * self.n for _ in range(self.n)]

        for i in range(self.n):
            for j in range(i + 1, self.n):
                dist = haversine_distance(
                    self.points[i][0], self.points[i][1],
                    self.points[j][0], self.points[j][1]
                )
                matrix[i][j] = dist
                matrix[j][i] = dist

        return matrix

    def get_distance(self, i: int, j: int) -> float:
        """Get distance between points i and j."""
        return self._matrix[i][j]

    def get_time(self, i: int, j: int, speed_kmh: Optional[float] = None) -> float:
        """Get travel time between points i and j in seconds."""
        return calculate_travel_time(self._matrix[i][j], speed_kmh)
