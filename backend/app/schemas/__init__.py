"""
Pydantic schemas for request/response validation.
"""
from app.schemas.common import (
    BaseSchema,
    TimestampMixin,
    PaginationParams,
    PaginatedResponse,
    MessageResponse,
    ErrorResponse,
)
from app.schemas.auth import (
    UserBase,
    UserCreate,
    UserUpdate,
    UserResponse,
    LoginRequest,
    TokenResponse,
    TokenPayload,
)
from app.schemas.order import (
    OrderBase,
    OrderCreate,
    OrderUpdate,
    OrderResponse,
    OrderListResponse,
    OrderCSVRow,
    OrderBulkCreate,
)
from app.schemas.vehicle import (
    VehicleBase,
    VehicleCreate,
    VehicleUpdate,
    VehicleResponse,
    VehicleListResponse,
    GPSPingCreate,
    GPSPingResponse,
)
from app.schemas.route import (
    RouteStopBase,
    RouteStopResponse,
    RouteStopWithDetails,
    RoutePlanBase,
    RoutePlanCreate,
    RoutePlanResponse,
    RoutePlanWithStops,
    OptimizeRequest,
    OptimizeResponse,
    ExecutionEventCreate,
    ExecutionEventResponse,
    VehicleRoute,
    RoutesByVehicle,
)
from app.schemas.kpi import (
    KPIResponse,
    KPIComparison,
    KPIDashboard,
    VehicleKPI,
)

__all__ = [
    # Common
    "BaseSchema",
    "TimestampMixin",
    "PaginationParams",
    "PaginatedResponse",
    "MessageResponse",
    "ErrorResponse",
    # Auth
    "UserBase",
    "UserCreate",
    "UserUpdate",
    "UserResponse",
    "LoginRequest",
    "TokenResponse",
    "TokenPayload",
    # Order
    "OrderBase",
    "OrderCreate",
    "OrderUpdate",
    "OrderResponse",
    "OrderListResponse",
    "OrderCSVRow",
    "OrderBulkCreate",
    # Vehicle
    "VehicleBase",
    "VehicleCreate",
    "VehicleUpdate",
    "VehicleResponse",
    "VehicleListResponse",
    "GPSPingCreate",
    "GPSPingResponse",
    # Route
    "RouteStopBase",
    "RouteStopResponse",
    "RouteStopWithDetails",
    "RoutePlanBase",
    "RoutePlanCreate",
    "RoutePlanResponse",
    "RoutePlanWithStops",
    "OptimizeRequest",
    "OptimizeResponse",
    "ExecutionEventCreate",
    "ExecutionEventResponse",
    "VehicleRoute",
    "RoutesByVehicle",
    # KPI
    "KPIResponse",
    "KPIComparison",
    "KPIDashboard",
    "VehicleKPI",
]
