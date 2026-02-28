"""
Vehicle service for CRUD operations.
"""
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundException, ValidationException
from app.models.vehicle import Vehicle, VehicleStatus, VehicleType
from app.schemas.vehicle import VehicleCreate, VehicleUpdate


class VehicleService:
    """Service for vehicle operations."""

    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, vehicle_id: UUID) -> Optional[Vehicle]:
        """Get vehicle by ID."""
        return self.db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()

    def get_by_plate(self, plate: str) -> Optional[Vehicle]:
        """Get vehicle by plate."""
        return self.db.query(Vehicle).filter(Vehicle.plate == plate.upper()).first()

    def get_list(
        self,
        skip: int = 0,
        limit: int = 100,
        status: Optional[VehicleStatus] = None,
        vehicle_type: Optional[VehicleType] = None,
    ) -> tuple[list[Vehicle], int]:
        """Get paginated list of vehicles with filters."""
        query = self.db.query(Vehicle)

        if status:
            query = query.filter(Vehicle.status == status)

        if vehicle_type:
            query = query.filter(Vehicle.type == vehicle_type)

        total = query.count()
        vehicles = query.offset(skip).limit(limit).all()

        return vehicles, total

    def create(self, vehicle_data: VehicleCreate) -> Vehicle:
        """Create a new vehicle."""
        # Check if plate exists
        if self.get_by_plate(vehicle_data.plate):
            raise ValidationException(
                f"Vehicle with plate {vehicle_data.plate} already exists"
            )

        vehicle = Vehicle(
            plate=vehicle_data.plate.upper(),
            name=vehicle_data.name,
            type=vehicle_data.type,
            capacity_weight=vehicle_data.capacity_weight,
            capacity_volume=vehicle_data.capacity_volume,
            cost_per_km=vehicle_data.cost_per_km,
            status=vehicle_data.status,
            driver_id=vehicle_data.driver_id,
        )

        self.db.add(vehicle)
        self.db.commit()
        self.db.refresh(vehicle)

        return vehicle

    def update(self, vehicle_id: UUID, vehicle_data: VehicleUpdate) -> Vehicle:
        """Update a vehicle."""
        vehicle = self.get_by_id(vehicle_id)

        if not vehicle:
            raise NotFoundException("Vehicle", str(vehicle_id))

        update_data = vehicle_data.model_dump(exclude_unset=True)

        # Check plate uniqueness if changing
        if 'plate' in update_data:
            existing = self.get_by_plate(update_data['plate'])
            if existing and existing.id != vehicle_id:
                raise ValidationException(
                    f"Vehicle with plate {update_data['plate']} already exists"
                )

        for field, value in update_data.items():
            setattr(vehicle, field, value)

        self.db.commit()
        self.db.refresh(vehicle)

        return vehicle

    def delete(self, vehicle_id: UUID) -> bool:
        """Delete a vehicle."""
        vehicle = self.get_by_id(vehicle_id)

        if not vehicle:
            raise NotFoundException("Vehicle", str(vehicle_id))

        if vehicle.status == VehicleStatus.ON_ROUTE:
            raise ValidationException(
                "Cannot delete vehicle that is currently on route"
            )

        self.db.delete(vehicle)
        self.db.commit()

        return True

    def update_status(
        self,
        vehicle_id: UUID,
        status: VehicleStatus,
        lat: Optional[float] = None,
        lon: Optional[float] = None
    ) -> Vehicle:
        """Update vehicle status and location."""
        vehicle = self.get_by_id(vehicle_id)

        if not vehicle:
            raise NotFoundException("Vehicle", str(vehicle_id))

        vehicle.status = status

        if lat is not None:
            vehicle.current_lat = lat
        if lon is not None:
            vehicle.current_lon = lon

        self.db.commit()
        self.db.refresh(vehicle)

        return vehicle

    def get_available_for_optimization(
        self,
        vehicle_ids: Optional[list[UUID]] = None
    ) -> list[Vehicle]:
        """Get vehicles available for optimization."""
        query = self.db.query(Vehicle).filter(
            Vehicle.status == VehicleStatus.AVAILABLE
        )

        if vehicle_ids:
            query = query.filter(Vehicle.id.in_(vehicle_ids))

        return query.all()

    def get_on_route(self) -> list[Vehicle]:
        """Get vehicles currently on route."""
        return self.db.query(Vehicle).filter(
            Vehicle.status == VehicleStatus.ON_ROUTE
        ).all()

    def get_stats(self) -> dict:
        """Get vehicle statistics."""
        from sqlalchemy import func

        total = self.db.query(func.count(Vehicle.id)).scalar() or 0

        status_counts = dict(
            self.db.query(Vehicle.status, func.count(Vehicle.id))
            .group_by(Vehicle.status)
            .all()
        )

        type_counts = dict(
            self.db.query(Vehicle.type, func.count(Vehicle.id))
            .group_by(Vehicle.type)
            .all()
        )

        return {
            "total": total,
            "by_status": status_counts,
            "by_type": type_counts,
        }
