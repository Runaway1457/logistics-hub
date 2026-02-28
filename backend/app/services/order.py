"""
Order service for CRUD operations.
"""
import csv
import io
from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundException, ValidationException
from app.models.order import Order, OrderStatus
from app.models.route import RouteStop, RouteStopStatus
from app.schemas.order import OrderCreate, OrderUpdate


class OrderService:
    """Service for order operations."""

    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, order_id: UUID) -> Optional[Order]:
        """Get order by ID."""
        return self.db.query(Order).filter(Order.id == order_id).first()

    def get_list(
        self,
        skip: int = 0,
        limit: int = 100,
        status: Optional[OrderStatus] = None,
        priority_min: Optional[int] = None,
        priority_max: Optional[int] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> tuple[list[Order], int]:
        """Get paginated list of orders with filters."""
        query = self.db.query(Order)

        if status:
            query = query.filter(Order.status == status)

        if priority_min is not None:
            query = query.filter(Order.priority >= priority_min)

        if priority_max is not None:
            query = query.filter(Order.priority <= priority_max)

        if date_from:
            query = query.filter(Order.time_window_start >= date_from)

        if date_to:
            query = query.filter(Order.time_window_end <= date_to)

        total = query.count()
        orders = query.order_by(Order.priority.desc(), Order.created_at).offset(skip).limit(limit).all()

        return orders, total

    def create(self, order_data: OrderCreate) -> Order:
        """Create a new order."""
        order = Order(
            source_channel=order_data.source_channel,
            customer_name=order_data.customer_name,
            customer_phone=order_data.customer_phone,
            address_text=order_data.address_text,
            lat=order_data.lat,
            lon=order_data.lon,
            weight=order_data.weight,
            volume=order_data.volume,
            priority=order_data.priority,
            time_window_start=order_data.time_window_start,
            time_window_end=order_data.time_window_end,
            notes=order_data.notes,
            status=OrderStatus.PENDING,
        )

        self.db.add(order)
        self.db.commit()
        self.db.refresh(order)

        return order

    def create_bulk(self, orders_data: list[OrderCreate]) -> list[Order]:
        """Create multiple orders."""
        orders = []
        for order_data in orders_data:
            order = Order(
                source_channel=order_data.source_channel,
                customer_name=order_data.customer_name,
                customer_phone=order_data.customer_phone,
                address_text=order_data.address_text,
                lat=order_data.lat,
                lon=order_data.lon,
                weight=order_data.weight,
                volume=order_data.volume,
                priority=order_data.priority,
                time_window_start=order_data.time_window_start,
                time_window_end=order_data.time_window_end,
                notes=order_data.notes,
                status=OrderStatus.PENDING,
            )
            orders.append(order)

        self.db.add_all(orders)
        self.db.commit()

        for order in orders:
            self.db.refresh(order)

        return orders

    def update(self, order_id: UUID, order_data: OrderUpdate) -> Order:
        """Update an order."""
        order = self.get_by_id(order_id)

        if not order:
            raise NotFoundException("Order", str(order_id))

        # Check if order can be modified
        if order.status in (OrderStatus.DELIVERED, OrderStatus.FAILED):
            raise ValidationException(
                "Cannot update order that is already completed"
            )

        update_data = order_data.model_dump(exclude_unset=True)

        for field, value in update_data.items():
            setattr(order, field, value)

        self.db.commit()
        self.db.refresh(order)

        return order

    def delete(self, order_id: UUID) -> bool:
        """Delete an order."""
        order = self.get_by_id(order_id)

        if not order:
            raise NotFoundException("Order", str(order_id))

        # Check if order is assigned to a route
        if order.status in (OrderStatus.ASSIGNED, OrderStatus.IN_PROGRESS):
            raise ValidationException(
                "Cannot delete order that is assigned to a route"
            )

        self.db.delete(order)
        self.db.commit()

        return True

    def update_status(self, order_id: UUID, status: OrderStatus) -> Order:
        """Update order status."""
        order = self.get_by_id(order_id)

        if not order:
            raise NotFoundException("Order", str(order_id))

        order.status = status
        self.db.commit()
        self.db.refresh(order)

        return order

    def import_csv(self, csv_content: str, source_channel: str = "csv") -> list[Order]:
        """Import orders from CSV content."""
        orders = []
        reader = csv.DictReader(io.StringIO(csv_content))

        for row in reader:
            try:
                order = Order(
                    source_channel=source_channel,
                    customer_name=row['customer_name'],
                    customer_phone=row.get('customer_phone'),
                    address_text=row['address_text'],
                    lat=float(row['lat']),
                    lon=float(row['lon']),
                    weight=float(row.get('weight', 1.0)),
                    volume=float(row.get('volume', 0.01)),
                    priority=int(row.get('priority', 5)),
                    time_window_start=datetime.fromisoformat(row['time_window_start']),
                    time_window_end=datetime.fromisoformat(row['time_window_end']),
                    notes=row.get('notes'),
                    status=OrderStatus.PENDING,
                )
                orders.append(order)
            except (KeyError, ValueError) as e:
                raise ValidationException(
                    f"Invalid CSV row: {row}. Error: {str(e)}"
                )

        self.db.add_all(orders)
        self.db.commit()

        for order in orders:
            self.db.refresh(order)

        return orders

    def get_pending_for_optimization(
        self,
        order_ids: Optional[list[UUID]] = None
    ) -> list[Order]:
        """Get orders pending for optimization."""
        query = self.db.query(Order).filter(
            Order.status == OrderStatus.PENDING
        )

        if order_ids:
            query = query.filter(Order.id.in_(order_ids))

        return query.order_by(Order.priority.desc()).all()

    def get_stats(self) -> dict:
        """Get order statistics."""
        total = self.db.query(func.count(Order.id)).scalar() or 0

        status_counts = dict(
            self.db.query(Order.status, func.count(Order.id))
            .group_by(Order.status)
            .all()
        )

        return {
            "total": total,
            "by_status": status_counts,
        }
