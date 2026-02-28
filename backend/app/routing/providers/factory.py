"""
Routing provider factory.

Returns the appropriate provider based on configuration.
"""
from typing import Optional

from app.core.config import settings
from app.core.logging import get_logger
from app.routing.providers.base import RoutingProvider
from app.routing.providers.haversine import HaversineProvider
from app.routing.providers.osrm import OSRMProvider

logger = get_logger(__name__)

_cached_provider: Optional[RoutingProvider] = None


def get_routing_provider(force_refresh: bool = False) -> RoutingProvider:
    """
    Get the configured routing provider.
    
    Priority:
    1. OSRM if OSRM_ENABLED=true and server is available
    2. Haversine as fallback
    
    Args:
        force_refresh: Force re-initialization of provider
        
    Returns:
        RoutingProvider instance
    """
    global _cached_provider
    
    if _cached_provider and not force_refresh:
        return _cached_provider
    
    if settings.osrm_enabled:
        logger.info("OSRM_ENABLED=true, attempting to use OSRM provider")
        provider = OSRMProvider(
            osrm_url=settings.osrm_url,
            fallback_to_haversine=True
        )
        
        if provider.is_available():
            logger.info(f"Using OSRM provider at {settings.osrm_url}")
            _cached_provider = provider
            return provider
        else:
            logger.warning("OSRM not available, falling back to Haversine")
    
    logger.info("Using Haversine provider (default)")
    _cached_provider = HaversineProvider()
    return _cached_provider


def reset_provider():
    """Reset cached provider (useful for testing)."""
    global _cached_provider
    _cached_provider = None
