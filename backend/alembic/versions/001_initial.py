"""Initial migration with all tables

Revision ID: 001_initial
Revises:
Create Date: 2024-01-01 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '001_initial'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create users table
    op.create_table(
        'users',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('email', sa.String(255), unique=True, nullable=False, index=True),
        sa.Column('hashed_password', sa.String(255), nullable=False),
        sa.Column('full_name', sa.String(255)),
        sa.Column('role', sa.String(50), nullable=False, default='driver'),
        sa.Column('is_active', sa.Boolean, nullable=False, default=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    # Create vehicles table
    op.create_table(
        'vehicles',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('plate', sa.String(20), unique=True, nullable=False, index=True),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('type', sa.String(50), nullable=False, default='MOTO'),
        sa.Column('capacity_weight', sa.Float, nullable=False, default=50.0),
        sa.Column('capacity_volume', sa.Float, nullable=False, default=0.5),
        sa.Column('cost_per_km', sa.Float, nullable=False, default=0.50),
        sa.Column('status', sa.String(50), nullable=False, default='AVAILABLE'),
        sa.Column('driver_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('current_lat', sa.Float),
        sa.Column('current_lon', sa.Float),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    # Create orders table
    op.create_table(
        'orders',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('source_channel', sa.String(100), nullable=False, default='manual'),
        sa.Column('customer_name', sa.String(255), nullable=False),
        sa.Column('customer_phone', sa.String(50)),
        sa.Column('address_text', sa.Text, nullable=False),
        sa.Column('lat', sa.Float, nullable=False),
        sa.Column('lon', sa.Float, nullable=False),
        sa.Column('weight', sa.Float, nullable=False, default=1.0),
        sa.Column('volume', sa.Float, nullable=False, default=0.01),
        sa.Column('priority', sa.Integer, nullable=False, default=5),
        sa.Column('time_window_start', sa.DateTime(timezone=True), nullable=False),
        sa.Column('time_window_end', sa.DateTime(timezone=True), nullable=False),
        sa.Column('status', sa.String(50), nullable=False, default='PENDING'),
        sa.Column('notes', sa.Text),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    # Create route_plans table
    op.create_table(
        'route_plans',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('algo_used', sa.String(100), nullable=False, default='heuristic'),
        sa.Column('status', sa.String(50), nullable=False, default='PLANNED'),
        sa.Column('hub_lat', sa.Float, nullable=False),
        sa.Column('hub_lon', sa.Float, nullable=False),
        sa.Column('total_distance_km', sa.Float, nullable=False, default=0.0),
        sa.Column('total_time_sec', sa.Integer, nullable=False, default=0),
        sa.Column('notes', sa.Text),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    # Create route_stops table
    op.create_table(
        'route_stops',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('route_plan_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('route_plans.id'), nullable=False, index=True),
        sa.Column('vehicle_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('vehicles.id'), nullable=False, index=True),
        sa.Column('order_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('orders.id'), nullable=False, index=True),
        sa.Column('sequence', sa.Integer, nullable=False),
        sa.Column('planned_arrival', sa.DateTime(timezone=True), nullable=False),
        sa.Column('planned_departure', sa.DateTime(timezone=True), nullable=False),
        sa.Column('planned_distance_from_prev_km', sa.Float, nullable=False, default=0.0),
        sa.Column('planned_travel_time_sec', sa.Integer, nullable=False, default=0),
        sa.Column('actual_arrival', sa.DateTime(timezone=True)),
        sa.Column('actual_departure', sa.DateTime(timezone=True)),
        sa.Column('status', sa.String(50), nullable=False, default='PENDING'),
        sa.Column('frozen', sa.Boolean, nullable=False, default=False),
        sa.Column('notes', sa.Text),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    # Create execution_events table
    op.create_table(
        'execution_events',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('route_plan_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('route_plans.id'), nullable=False, index=True),
        sa.Column('vehicle_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('vehicles.id'), nullable=False, index=True),
        sa.Column('order_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('orders.id'), nullable=True, index=True),
        sa.Column('event_type', sa.String(50), nullable=False),
        sa.Column('ts', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('lat', sa.Float),
        sa.Column('lon', sa.Float),
        sa.Column('notes', sa.Text),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    # Create gps_pings table
    op.create_table(
        'gps_pings',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('vehicle_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('vehicles.id'), nullable=False, index=True),
        sa.Column('ts', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), index=True),
        sa.Column('lat', sa.Float, nullable=False),
        sa.Column('lon', sa.Float, nullable=False),
        sa.Column('speed', sa.Float),
        sa.Column('heading', sa.Float),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    # Create indexes
    op.create_index('ix_orders_status', 'orders', ['status'])
    op.create_index('ix_orders_priority', 'orders', ['priority'])
    op.create_index('ix_vehicles_status', 'vehicles', ['status'])


def downgrade() -> None:
    op.drop_table('gps_pings')
    op.drop_table('execution_events')
    op.drop_table('route_stops')
    op.drop_table('route_plans')
    op.drop_table('orders')
    op.drop_table('vehicles')
    op.drop_table('users')
