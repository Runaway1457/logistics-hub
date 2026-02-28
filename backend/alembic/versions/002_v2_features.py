"""V2 features migration

Revision ID: 002_v2
Revises: 001_initial
Create Date: 2024-01-15

Adds:
- external_id and dedup_hash to orders
- failure_reason to orders
- VehicleAssignment table
- DistanceCache table
- New indices
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '002_v2'
down_revision = '001_initial'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add new columns to orders
    op.add_column('orders', sa.Column('external_id', sa.String(255), nullable=True))
    op.add_column('orders', sa.Column('dedup_hash', sa.String(64), nullable=True))
    op.add_column('orders', sa.Column('failure_reason', sa.String(50), nullable=True))
    
    # Create indices for orders
    op.create_index('ix_orders_external_id', 'orders', ['external_id'])
    op.create_index('ix_orders_dedup_hash', 'orders', ['dedup_hash'])
    op.create_index('ix_orders_status_created', 'orders', ['status', 'created_at'])
    op.create_index('ix_orders_time_window_end', 'orders', ['time_window_end'])
    
    # Create vehicle_assignments table
    op.create_table(
        'vehicle_assignments',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('vehicle_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('vehicles.id', ondelete='CASCADE'), nullable=False),
        sa.Column('active', sa.Boolean(), default=True, nullable=False),
        sa.Column('assigned_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('unassigned_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('notes', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_vehicle_assignments_user_id', 'vehicle_assignments', ['user_id'])
    op.create_index('ix_vehicle_assignments_vehicle_id', 'vehicle_assignments', ['vehicle_id'])
    
    # Create distance_cache table
    op.create_table(
        'distance_cache',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('from_lat', sa.Float(), nullable=False),
        sa.Column('from_lon', sa.Float(), nullable=False),
        sa.Column('to_lat', sa.Float(), nullable=False),
        sa.Column('to_lon', sa.Float(), nullable=False),
        sa.Column('distance_km', sa.Float(), nullable=False),
        sa.Column('duration_sec', sa.Integer(), nullable=False),
        sa.Column('provider', sa.String(50), nullable=False),
        sa.Column('geometry', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_distance_cache_route', 'distance_cache', ['from_lat', 'from_lon', 'to_lat', 'to_lon'])
    
    # Add vehicle status index
    op.create_index('ix_vehicles_status', 'vehicles', ['status'])


def downgrade() -> None:
    # Remove vehicle status index
    op.drop_index('ix_vehicles_status', 'vehicles')
    
    # Drop distance_cache table
    op.drop_index('ix_distance_cache_route', 'distance_cache')
    op.drop_table('distance_cache')
    
    # Drop vehicle_assignments table
    op.drop_index('ix_vehicle_assignments_vehicle_id', 'vehicle_assignments')
    op.drop_index('ix_vehicle_assignments_user_id', 'vehicle_assignments')
    op.drop_table('vehicle_assignments')
    
    # Remove order indices
    op.drop_index('ix_orders_time_window_end', 'orders')
    op.drop_index('ix_orders_status_created', 'orders')
    op.drop_index('ix_orders_dedup_hash', 'orders')
    op.drop_index('ix_orders_external_id', 'orders')
    
    # Remove new columns from orders
    op.drop_column('orders', 'failure_reason')
    op.drop_column('orders', 'dedup_hash')
    op.drop_column('orders', 'external_id')
