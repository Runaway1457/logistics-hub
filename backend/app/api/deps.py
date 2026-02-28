"""
Centralized dependencies for API endpoints.

This module provides reusable dependencies for authentication and authorization
across all API endpoints, avoiding circular imports.
"""
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.user import User
from app.services.auth import AuthService

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Session = Depends(get_db)
) -> User:
    """
    Get current authenticated user from JWT token.
    
    This is the base dependency for all authenticated endpoints.
    
    Returns:
        User: The authenticated user
        
    Raises:
        HTTPException: 401 if credentials are invalid
        HTTPException: 403 if user account is disabled
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception

    user_id = payload.get("sub")
    if user_id is None:
        raise credentials_exception

    auth_service = AuthService(db)
    user = auth_service.get_by_id(user_id)

    if user is None:
        raise credentials_exception

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled"
        )

    return user


async def get_current_dispatcher(
    current_user: User = Depends(get_current_user)
) -> User:
    """
    Require dispatcher role.
    
    Use this dependency for endpoints that require dispatcher (admin) privileges.
    
    Returns:
        User: The authenticated dispatcher user
        
    Raises:
        HTTPException: 403 if user is not a dispatcher
    """
    if current_user.role != "dispatcher":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Dispatcher access required"
        )
    return current_user


async def get_current_driver(
    current_user: User = Depends(get_current_user)
) -> User:
    """
    Require driver role (or dispatcher).
    
    Use this dependency for endpoints that driver users can access.
    Dispatchers can also access these endpoints.
    
    Returns:
        User: The authenticated driver/dispatcher user
        
    Raises:
        HTTPException: 403 if user is not a driver or dispatcher
    """
    if current_user.role not in ("dispatcher", "driver"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Driver access required"
        )
    return current_user


def require_role(required_role: str):
    """
    Dependency factory that requires a specific role.
    
    Usage:
        @router.post("/endpoint")
        async def endpoint(user: User = Depends(require_role("dispatcher"))):
            ...
    
    Args:
        required_role: The role required to access the endpoint
        
    Returns:
        Dependency function that checks the role
    """
    async def role_checker(
        current_user: User = Depends(get_current_user)
    ) -> User:
        if current_user.role != required_role:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"{required_role.capitalize()} access required"
            )
        return current_user
    return role_checker


def require_roles(*allowed_roles: str):
    """
    Dependency factory that requires one of the specified roles.
    
    Usage:
        @router.post("/endpoint")
        async def endpoint(user: User = Depends(require_roles("dispatcher", "driver"))):
            ...
    
    Args:
        allowed_roles: The roles allowed to access the endpoint
        
    Returns:
        Dependency function that checks the roles
    """
    async def role_checker(
        current_user: User = Depends(get_current_user)
    ) -> User:
        if current_user.role not in allowed_roles:
            roles_str = " or ".join(allowed_roles)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"{roles_str.capitalize()} access required"
            )
        return current_user
    return role_checker
