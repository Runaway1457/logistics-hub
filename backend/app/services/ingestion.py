"""
Order ingestion service with deduplication.

Handles:
- Multi-channel ingestion (CSV, JSON, API)
- Deduplication by external_id and approximate hash
- Background triggers for optimization
"""
import hashlib
from datetime import datetime, timedelta
from typing import Optional
from uuid import UUID

from fastapi import BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy import and_, func

from app.core.config import settings
from app.core.logging import get_logger
from app.models.order import Order, OrderStatus, SourceChannel
from app.services.orchestration import OrchestrationService

logger = get_logger(__name__)


class IngestionService:
    """Service for order ingestion with deduplication."""

    def __init__(self, db: Session):
        self.db = db

    def generate_dedup_hash(
        self,
        customer_name: str,
        lat: float,
        lon: float,
        time_window_start: datetime,
        volume: float
    ) -> str:
        """
        Generate a hash for approximate deduplication.
        
        Used when external_id is not provided.
        Deduplicates orders that are similar within a time window.
        """
        # Round coordinates to reduce cardinality
        lat_r = round(lat, 4)
        lon_r = round(lon, 4)
        volume_r = round(volume, 3)
        
        # Create hash string
        hash_str = f"{customer_name.lower()}|{lat_r}|{lon_r}|{time_window_start.isoformat()}|{volume_r}"
        
        return hashlib.sha256(hash_str.encode()).hexdigest()[:32]

    def check_duplicate_by_external_id(
        self,
        source_channel: str,
        external_id: str
    ) -> Optional[Order]:
        """
        Check for duplicate order by external_id.
        
        Args:
            source_channel: Source channel
            external_id: External system ID
            
        Returns:
            Existing Order if duplicate found, None otherwise
        """
        return self.db.query(Order).filter(
            and_(
                Order.source_channel == source_channel,
                Order.external_id == external_id
            )
        ).first()

    def check_duplicate_by_hash(
        self,
        dedup_hash: str,
        window_minutes: Optional[int] = None
    ) -> Optional[Order]:
        """
        Check for approximate duplicate by hash within time window.
        
        Args:
            dedup_hash: Deduplication hash
            window_minutes: Time window for deduplication
            
        Returns:
            Existing Order if duplicate found, None otherwise
        """
        window = window_minutes or settings.dedup_window_minutes
        cutoff = datetime.utcnow() - timedelta(minutes=window)
        
        return self.db.query(Order).filter(
            and_(
                Order.dedup_hash == dedup_hash,
                Order.created_at >= cutoff
            )
        ).first()

    def ingest_order(
        self,
        customer_name: str,
        address_text: str,
        lat: float,
        lon: float,
        time_window_start: datetime,
        time_window_end: datetime,
        weight: float = 1.0,
        volume: float = 0.01,
        priority: int = 5,
        source_channel: str = "API",
        external_id: Optional[str] = None,
        customer_phone: Optional[str] = None,
        notes: Optional[str] = None,
        skip_dedup: bool = False,
        background_tasks: Optional[BackgroundTasks] = None
    ) -> tuple[Order, bool]:
        """
        Ingest a new order with deduplication.
        
        Args:
            customer_name: Customer name
            address_text: Delivery address
            lat, lon: Coordinates
            time_window_start, time_window_end: Delivery window
            weight, volume: Order dimensions
            priority: Priority (1-10)
            source_channel: Source channel
            external_id: External system ID for dedup
            customer_phone: Customer phone
            notes: Additional notes
            skip_dedup: Skip deduplication check
            background_tasks: FastAPI background tasks
            
        Returns:
            Tuple of (Order, is_new) where is_new indicates if order was created
        """
        # Check deduplication
        if not skip_dedup and external_id:
            existing = self.check_duplicate_by_external_id(source_channel, external_id)
            if existing:
                logger.info(
                    f"INGEST_DUPLICATE: order already exists via external_id",
                    extra={"source_channel": source_channel, "external_id": external_id}
                )
                return existing, False

        # Generate dedup hash if no external_id
        dedup_hash = None
        if not skip_dedup and not external_id:
            dedup_hash = self.generate_dedup_hash(
                customer_name, lat, lon, time_window_start, volume
            )
            existing = self.check_duplicate_by_hash(dedup_hash)
            if existing:
                logger.info(
                    f"INGEST_DUPLICATE: order already exists via hash",
                    extra={"dedup_hash": dedup_hash}
                )
                return existing, False

        # Create new order
        order = Order(
            source_channel=source_channel,
            external_id=external_id,
            customer_name=customer_name,
            customer_phone=customer_phone,
            address_text=address_text,
            lat=lat,
            lon=lon,
            weight=weight,
            volume=volume,
            priority=priority,
            time_window_start=time_window_start,
            time_window_end=time_window_end,
            status=OrderStatus.PENDING,
            notes=notes,
            dedup_hash=dedup_hash
        )

        self.db.add(order)
        self.db.commit()
        self.db.refresh(order)

        logger.info(
            f"INGEST_ORDER_CREATED: order_id={order.id}, source={source_channel}",
            extra={
                "order_id": str(order.id),
                "source_channel": source_channel,
                "external_id": external_id,
                "priority": priority
            }
        )

        # Trigger background optimization check if needed
        if background_tasks:
            orchestration = OrchestrationService(self.db)
            orchestration.maybe_trigger_reoptimize_async(background_tasks)

        return order, True

    def ingest_batch(
        self,
        orders: list[dict],
        source_channel: str = "API",
        skip_dedup: bool = False,
        background_tasks: Optional[BackgroundTasks] = None
    ) -> dict:
        """
        Ingest multiple orders at once.
        
        Args:
            orders: List of order dicts
            source_channel: Source channel for all orders
            skip_dedup: Skip deduplication
            background_tasks: FastAPI background tasks
            
        Returns:
            Dict with created_count, duplicate_count, and order_ids
        """
        created_count = 0
        duplicate_count = 0
        order_ids = []
        errors = []

        for i, order_data in enumerate(orders):
            try:
                order, is_new = self.ingest_order(
                    customer_name=order_data.get("customer_name", f"Customer {i}"),
                    address_text=order_data.get("address_text", "Unknown address"),
                    lat=order_data.get("lat", 0.0),
                    lon=order_data.get("lon", 0.0),
                    time_window_start=order_data.get("time_window_start", datetime.utcnow()),
                    time_window_end=order_data.get("time_window_end", datetime.utcnow() + timedelta(hours=4)),
                    weight=order_data.get("weight", 1.0),
                    volume=order_data.get("volume", 0.01),
                    priority=order_data.get("priority", 5),
                    source_channel=order_data.get("source_channel", source_channel),
                    external_id=order_data.get("external_id"),
                    customer_phone=order_data.get("customer_phone"),
                    notes=order_data.get("notes"),
                    skip_dedup=skip_dedup
                )
                
                if is_new:
                    created_count += 1
                    order_ids.append(str(order.id))
                else:
                    duplicate_count += 1
                    
            except Exception as e:
                errors.append({"index": i, "error": str(e)})
                logger.error(f"INGEST_BATCH_ERROR: index={i}, error={str(e)}")

        # Trigger optimization check after batch
        if background_tasks and created_count > 0:
            orchestration = OrchestrationService(self.db)
            orchestration.maybe_trigger_reoptimize_async(background_tasks)

        logger.info(
            f"INGEST_BATCH_COMPLETE: created={created_count}, duplicates={duplicate_count}, errors={len(errors)}",
            extra={"source_channel": source_channel}
        )

        return {
            "created_count": created_count,
            "duplicate_count": duplicate_count,
            "order_ids": order_ids,
            "errors": errors
        }

    def get_ingestion_stats(self) -> dict:
        """Get ingestion statistics by channel."""
        stats = self.db.query(
            Order.source_channel,
            Order.status,
            func.count(Order.id).label("count")
        ).group_by(
            Order.source_channel,
            Order.status
        ).all()

        result = {
            "by_channel": {},
            "total_pending": 0,
            "total_assigned": 0,
            "total_completed": 0
        }

        for source_channel, status, count in stats:
            if source_channel not in result["by_channel"]:
                result["by_channel"][source_channel] = {}
            result["by_channel"][source_channel][status] = count

            if status == OrderStatus.PENDING:
                result["total_pending"] += count
            elif status == OrderStatus.ASSIGNED:
                result["total_assigned"] += count
            elif status in (OrderStatus.DELIVERED, OrderStatus.FAILED):
                result["total_completed"] += count

        return result
