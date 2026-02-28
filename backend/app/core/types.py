"""
Cross-database compatible types for SQLAlchemy.

Provides a GUID type that works with both PostgreSQL (native UUID) and SQLite (as CHAR/STRING).
"""
import uuid
from typing import Any, Optional

from sqlalchemy import String, TypeDecorator
from sqlalchemy.dialects.postgresql import UUID as PG_UUID


class GUID(TypeDecorator):
    """
    Platform-independent GUID type that stores UUID as CHAR(36) on SQLite
    and as native UUID on PostgreSQL.

    Usage:
        id: Mapped[GUID] = mapped_column(GUID(), primary_key=True, default=uuid4)
    """

    impl = String(36)
    cache_ok = True

    def load_dialect_impl(self, dialect: Any) -> Any:
        """
        Load the dialect-specific implementation.

        For PostgreSQL, use the native UUID type.
        For other dialects (SQLite, etc.), use CHAR(36).
        """
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_UUID(as_uuid=True))
        else:
            return dialect.type_descriptor(String(36))

    def process_bind_param(self, value: Any, dialect: Any) -> Optional[str]:
        """
        Process the value before binding to the database.

        Converts UUID objects to string representation for non-PostgreSQL databases.
        """
        if value is None:
            return value

        if dialect.name == "postgresql":
            return value

        # For SQLite and others, convert UUID to string
        if isinstance(value, uuid.UUID):
            return str(value)

        # If it's already a string, return it
        return value

    def process_result_value(self, value: Any, dialect: Any) -> Optional[uuid.UUID]:
        """
        Process the value after loading from the database.

        Converts string representation back to UUID object.
        """
        if value is None:
            return value

        if isinstance(value, uuid.UUID):
            return value

        # Convert string to UUID
        return uuid.UUID(value)
