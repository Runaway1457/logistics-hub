"""
Database seeding utility for initial data.
"""
from datetime import datetime, timedelta
import random

from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.security import get_password_hash
from app.models.user import User
from app.models.vehicle import Vehicle, VehicleType, VehicleStatus
from app.models.order import Order, OrderStatus, SourceChannel
from app.models.assignment import VehicleAssignment


def seed_users(db: Session) -> list[User]:
    """Seed initial users."""
    users = [
        User(
            email="dispatcher@example.com",
            hashed_password=get_password_hash("dispatcher123"),
            full_name="Dispatcher Admin",
            role="dispatcher",
            is_active=True,
        ),
        User(
            email="driver1@example.com",
            hashed_password=get_password_hash("driver123"),
            full_name="João Motorista",
            role="driver",
            is_active=True,
        ),
        User(
            email="driver2@example.com",
            hashed_password=get_password_hash("driver123"),
            full_name="Maria Motorista",
            role="driver",
            is_active=True,
        ),
        User(
            email="driver3@example.com",
            hashed_password=get_password_hash("driver123"),
            full_name="Pedro Motoboy",
            role="driver",
            is_active=True,
        ),
        User(
            email="driver4@example.com",
            hashed_password=get_password_hash("driver123"),
            full_name="Ana Entregadora",
            role="driver",
            is_active=True,
        ),
    ]

    for user in users:
        existing = db.query(User).filter(User.email == user.email).first()
        if not existing:
            db.add(user)

    db.commit()
    
    # Return all users including existing ones
    return db.query(User).all()


def seed_vehicles(db: Session) -> list[Vehicle]:
    """Seed initial vehicles."""
    vehicles_data = [
        {"plate": "MOT-1234", "name": "Moto 01", "type": VehicleType.MOTO,
         "capacity_weight": 30.0, "capacity_volume": 0.2, "cost_per_km": 0.50},
        {"plate": "MOT-5678", "name": "Moto 02", "type": VehicleType.MOTO,
         "capacity_weight": 30.0, "capacity_volume": 0.2, "cost_per_km": 0.50},
        {"plate": "VAN-1111", "name": "Van 01", "type": VehicleType.VAN,
         "capacity_weight": 500.0, "capacity_volume": 5.0, "cost_per_km": 0.80},
        {"plate": "VAN-2222", "name": "Van 02", "type": VehicleType.VAN,
         "capacity_weight": 800.0, "capacity_volume": 8.0, "cost_per_km": 0.90},
        {"plate": "MOT-9999", "name": "Moto 03", "type": VehicleType.MOTO,
         "capacity_weight": 25.0, "capacity_volume": 0.15, "cost_per_km": 0.45},
    ]

    for data in vehicles_data:
        existing = db.query(Vehicle).filter(Vehicle.plate == data["plate"]).first()
        if not existing:
            vehicle = Vehicle(
                plate=data["plate"],
                name=data["name"],
                type=data["type"],
                capacity_weight=data["capacity_weight"],
                capacity_volume=data["capacity_volume"],
                cost_per_km=data["cost_per_km"],
                status=VehicleStatus.AVAILABLE,
            )
            db.add(vehicle)

    db.commit()
    return db.query(Vehicle).all()


def seed_vehicle_assignments(db: Session) -> list[VehicleAssignment]:
    """Seed vehicle assignments for drivers."""
    # Get drivers and vehicles
    drivers = {f"driver{i}@example.com": u for i, u in enumerate(db.query(User).filter(User.role == "driver").all(), 1)}
    vehicles = {f"MOT-1234": 0, "MOT-5678": 1, "VAN-1111": 2, "VAN-2222": 3}
    vehicle_list = db.query(Vehicle).all()
    
    assignments = []
    
    # Assign driver1 -> MOT-1234, driver2 -> MOT-5678, etc.
    assignment_map = [
        ("driver1@example.com", "MOT-1234"),
        ("driver2@example.com", "MOT-5678"),
        ("driver3@example.com", "VAN-1111"),
        ("driver4@example.com", "VAN-2222"),
    ]
    
    for driver_email, plate in assignment_map:
        driver = drivers.get(driver_email)
        vehicle = next((v for v in vehicle_list if v.plate == plate), None)
        
        if driver and vehicle:
            # Check if assignment already exists
            existing = db.query(VehicleAssignment).filter(
                VehicleAssignment.user_id == driver.id,
                VehicleAssignment.vehicle_id == vehicle.id,
                VehicleAssignment.active == True
            ).first()
            
            if not existing:
                assignment = VehicleAssignment(
                    user_id=driver.id,
                    vehicle_id=vehicle.id,
                    active=True
                )
                db.add(assignment)
                assignments.append(assignment)
                
                # Also update legacy driver_id on vehicle
                vehicle.driver_id = driver.id
    
    db.commit()
    return assignments


def seed_sample_orders(
    db: Session,
    num_orders: int = 25,
    hub_lat: float = -23.5505,
    hub_lon: float = -46.6333,
    radius_km: float = 10.0
) -> list[Order]:
    """Seed sample orders around a hub location."""
    from app.utils.distance import generate_random_point

    streets = [
        "Rua das Flores", "Av. Paulista", "Rua Augusta", "Av. Brasil",
        "Rua Oscar Freire", "Av. Rebouças", "Rua da Consolação",
        "Av. Faria Lima", "Rua Haddock Lobo", "Av. Brigadeiro Faria Lima",
        "Rua Pamplona", "Av. Santo Amaro", "Rua Verbo Divino",
        "Av. Moreira Guimarães", "Rua dos Pinheiros", "Av. Pedro Álvares Cabral",
        "Rua Bela Cintra", "Av. Europa", "Rua Gaspar Fernandes",
        "Av. Cidade Jardim"
    ]

    neighborhoods = [
        "Centro", "Pinheiros", "Vila Madalena", "Jardins", "Moema",
        "Itaim Bibi", "Brooklin", "Vila Mariana", "Liberdade", "Bela Vista"
    ]

    customer_names = [
        "Maria Silva", "João Santos", "Ana Oliveira", "Pedro Costa",
        "Lucia Ferreira", "Carlos Souza", "Juliana Lima", "Ricardo Almeida",
        "Fernanda Rocha", "Marcos Pereira", "Camila Dias", "Rafael Mendes",
        "Patricia Nunes", "Bruno Carvalho", "Amanda Ribeiro", "Lucas Martins",
        "Beatriz Gomes", "Gabriel Rodrigues", "Isabela Castro", "Thiago Moreira"
    ]

    orders = []
    now = datetime.utcnow()
    base_time = now.replace(hour=8, minute=0, second=0, microsecond=0)

    for i in range(num_orders):
        # Generate random location
        lat, lon = generate_random_point(hub_lat, hub_lon, radius_km)

        # Create time window (2-hour windows between 8am and 6pm)
        window_start_hour = random.randint(8, 16)
        window_start = base_time + timedelta(hours=window_start_hour - 8)
        window_end = window_start + timedelta(hours=2)

        street = random.choice(streets)
        number = random.randint(100, 2000)
        neighborhood = random.choice(neighborhoods)

        # Generate external_id for some orders (to demonstrate dedup)
        external_id = f"SEED-{i+1:04d}" if random.random() > 0.3 else None

        order = Order(
            source_channel=SourceChannel.MANUAL.value if random.random() > 0.3 else random.choice([
                SourceChannel.ECOM.value, SourceChannel.B2B.value, SourceChannel.MARKETPLACE.value
            ]),
            external_id=external_id,
            customer_name=random.choice(customer_names),
            customer_phone=f"11 9{random.randint(1000, 9999)}-{random.randint(1000, 9999)}",
            address_text=f"{street}, {number} - {neighborhood}, São Paulo",
            lat=lat,
            lon=lon,
            weight=round(random.uniform(0.5, 15.0), 2),
            volume=round(random.uniform(0.01, 0.5), 3),
            priority=random.randint(1, 10),
            time_window_start=window_start,
            time_window_end=window_end,
            status=OrderStatus.PENDING,
        )
        orders.append(order)

    db.add_all(orders)
    db.commit()

    for order in orders:
        db.refresh(order)

    return orders


def run_seed():
    """Run the complete seed process."""
    db = SessionLocal()

    try:
        print("Seeding users...")
        users = seed_users(db)
        print(f"Created/verified {len(users)} users")

        print("Seeding vehicles...")
        vehicles = seed_vehicles(db)
        print(f"Created/verified {len(vehicles)} vehicles")

        print("Seeding vehicle assignments...")
        assignments = seed_vehicle_assignments(db)
        print(f"Created {len(assignments)} vehicle assignments")

        # Only seed orders if none exist
        existing_orders = db.query(Order).count()
        if existing_orders == 0:
            print("Seeding sample orders...")
            orders = seed_sample_orders(db, num_orders=25)
            print(f"Created {len(orders)} sample orders")
        else:
            print(f"Found {existing_orders} existing orders, skipping...")

        print("\n" + "=" * 50)
        print("Seed completed successfully!")
        print("=" * 50)
        print("\nDefault users:")
        print("  - dispatcher@example.com / dispatcher123 (Dispatcher)")
        print("  - driver1@example.com / driver123 (Driver -> MOT-1234)")
        print("  - driver2@example.com / driver123 (Driver -> MOT-5678)")
        print("  - driver3@example.com / driver123 (Driver -> VAN-1111)")
        print("  - driver4@example.com / driver123 (Driver -> VAN-2222)")

    except Exception as e:
        print(f"Error during seed: {e}")
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()
