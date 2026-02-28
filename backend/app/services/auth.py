"""
Authentication service.
"""
from datetime import timedelta
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import UnauthorizedException, ConflictException
from app.core.security import (
    create_access_token,
    verify_password,
    get_password_hash,
)
from app.models.user import User
from app.schemas.auth import UserCreate, UserResponse


class AuthService:
    """Service for authentication operations."""

    def __init__(self, db: Session):
        self.db = db

    def get_by_email(self, email: str) -> Optional[User]:
        """Get user by email."""
        return self.db.query(User).filter(User.email == email.lower()).first()

    def get_by_id(self, user_id: UUID) -> Optional[User]:
        """Get user by ID."""
        return self.db.query(User).filter(User.id == user_id).first()

    def create_user(self, user_data: UserCreate) -> User:
        """Create a new user."""
        # Check if email exists
        if self.get_by_email(user_data.email):
            raise ConflictException(
                f"User with email {user_data.email} already exists"
            )

        # Create user
        user = User(
            email=user_data.email.lower(),
            hashed_password=get_password_hash(user_data.password),
            full_name=user_data.full_name,
            role=user_data.role,
        )

        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)

        return user

    def authenticate(self, email: str, password: str) -> User:
        """Authenticate user with email and password."""
        user = self.get_by_email(email)

        if not user:
            raise UnauthorizedException("Invalid email or password")

        if not user.is_active:
            raise UnauthorizedException("User account is disabled")

        if not verify_password(password, user.hashed_password):
            raise UnauthorizedException("Invalid email or password")

        return user

    def login(self, email: str, password: str) -> dict:
        """Login user and return token."""
        user = self.authenticate(email, password)

        access_token = create_access_token(
            subject=str(user.id),
            role=user.role,
            expires_delta=timedelta(minutes=settings.access_token_expire_minutes)
        )

        return {
            "access_token": access_token,
            "token_type": "bearer",
            "expires_in": settings.access_token_expire_minutes * 60,
            "user": UserResponse.model_validate(user)
        }

    def update_password(
        self,
        user_id: UUID,
        current_password: str,
        new_password: str
    ) -> User:
        """Update user password."""
        user = self.get_by_id(user_id)

        if not user:
            raise UnauthorizedException("User not found")

        if not verify_password(current_password, user.hashed_password):
            raise UnauthorizedException("Invalid current password")

        user.hashed_password = get_password_hash(new_password)
        self.db.commit()
        self.db.refresh(user)

        return user
