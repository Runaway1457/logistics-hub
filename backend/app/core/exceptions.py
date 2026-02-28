"""
Custom exceptions for the application.
"""
from typing import Any, Dict, Optional


class LogisticsException(Exception):
    """Base exception for logistics application."""

    def __init__(
        self,
        message: str,
        status_code: int = 500,
        details: Optional[Dict[str, Any]] = None
    ):
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        super().__init__(self.message)


class NotFoundException(LogisticsException):
    """Resource not found."""

    def __init__(self, resource: str, identifier: str):
        super().__init__(
            message=f"{resource} not found: {identifier}",
            status_code=404,
            details={"resource": resource, "identifier": identifier}
        )


class ValidationException(LogisticsException):
    """Validation error."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            status_code=422,
            details=details
        )


class UnauthorizedException(LogisticsException):
    """Authentication failed."""

    def __init__(self, message: str = "Could not validate credentials"):
        super().__init__(
            message=message,
            status_code=401
        )


class ForbiddenException(LogisticsException):
    """Permission denied."""

    def __init__(self, message: str = "Not enough permissions"):
        super().__init__(
            message=message,
            status_code=403
        )


class AuthorizationException(LogisticsException):
    """Authorization failed - user lacks permission for specific resource."""

    def __init__(self, message: str = "Not authorized for this resource"):
        super().__init__(
            message=message,
            status_code=403
        )


class ConflictException(LogisticsException):
    """Resource conflict."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            status_code=409,
            details=details
        )


class OptimizationException(LogisticsException):
    """Optimization engine error."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            status_code=500,
            details=details
        )


class NoFeasibleSolutionException(OptimizationException):
    """No feasible solution found for optimization."""

    def __init__(self, message: str = "No feasible solution found for the given constraints"):
        super().__init__(message=message)
        self.status_code = 422
