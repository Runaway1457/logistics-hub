"""
Core module: configuration, security, database, exceptions, and logging.
"""
from app.core.config import settings, get_settings
from app.core.database import Base, get_db, get_db_context, SessionLocal, engine
from app.core.security import (
    create_access_token,
    decode_access_token,
    verify_password,
    get_password_hash,
)
from app.core.exceptions import (
    LogisticsException,
    NotFoundException,
    ValidationException,
    UnauthorizedException,
    ForbiddenException,
    ConflictException,
    OptimizationException,
    NoFeasibleSolutionException,
)
from app.core.logging import configure_logging, get_logger, set_request_id

__all__ = [
    # Config
    "settings",
    "get_settings",
    # Database
    "Base",
    "get_db",
    "get_db_context",
    "SessionLocal",
    "engine",
    # Security
    "create_access_token",
    "decode_access_token",
    "verify_password",
    "get_password_hash",
    # Exceptions
    "LogisticsException",
    "NotFoundException",
    "ValidationException",
    "UnauthorizedException",
    "ForbiddenException",
    "ConflictException",
    "OptimizationException",
    "NoFeasibleSolutionException",
    # Logging
    "configure_logging",
    "get_logger",
    "set_request_id",
]
