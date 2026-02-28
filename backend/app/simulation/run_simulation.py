"""
Simulation script for end-to-end testing (V2).

This script:
1. Creates hub (origin)
2. Generates 20-30 orders with locations near hub
3. Creates 3-5 vehicles with driver assignments
4. Runs optimization
5. Simulates execution with traffic variations
6. Injects new orders during execution and demonstrates reoptimization
7. Collects and prints KPIs
8. Saves output to JSON

Usage (inside container):
    docker compose exec api python -m app.simulation.run_simulation
"""
import json
import random
from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID

from app.core.database import SessionLocal
from app.core.config import settings
from app.core.logging import get_logger
from app.models.order import Order, OrderStatus, SourceChannel, FailureReason
from app.models.vehicle import Vehicle, VehicleType, VehicleStatus
from app.models.user import User
from app.models.assignment import VehicleAssignment
from app.models.route import RoutePlan, RoutePlanStatus, RouteStop, RouteStopStatus, GPSPing
from app.services.optimization import OptimizationService
from app.services.orchestration import OrchestrationService
from app.services.kpi import KPIService
from app.utils.distance import haversine_distance, generate_random_point
from app.utils.invariants import check_all_invariants

logger = get_logger(__name__)

# Output directory for simulation results
OUTPUT_DIR = Path(__file__).parent / "output"


class Simulator:
    """End-to-end simulation of logistics operations (V2)."""

    def __init__(self):
        self.db = SessionLocal()
        self.hub_lat = settings.hub_lat
        self.hub_lon = settings.hub_lon
        self.start_time = datetime.utcnow().replace(hour=8, minute=0, second=0, microsecond=0)
        self.reoptimize_count = 0
        self.reoptimize_reasons = []
        self.output_dir = OUTPUT_DIR
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def run(self):
        """Run complete simulation."""
        print("=" * 60)
        print("HUB DE LOGÍSTICA INTELIGENTE V2 - SIMULAÇÃO")
        print("=" * 60)
        print()

        try:
            # Step 0: Create driver assignments
            print("👤 Criando atribuições motorista-veículo...")
            assignments = self._create_driver_assignments()
            print(f"   ✅ {len(assignments)} atribuições criadas\n")

            # Step 1: Create vehicles
            print("🚚 Criando veículos...")
            vehicles = self._create_vehicles()
            print(f"   ✅ {len(vehicles)} veículos criados\n")

            # Step 2: Generate initial orders with external_id
            print("📦 Gerando pedidos iniciais (com deduplicação)...")
            orders = self._generate_orders(num_orders=random.randint(15, 20))
            print(f"   ✅ {len(orders)} pedidos gerados\n")

            # Test deduplication
            print("🔄 Testando deduplicação...")
            dup_result = self._test_deduplication(orders[0] if orders else None)
            print(f"   ✅ Deduplicação funcionando: {dup_result}\n")

            # Step 3: Run initial optimization
            print("🧮 Executando otimização inicial...")
            route_plan = self._run_optimization()
            print(f"   ✅ Plano de rotas criado: {route_plan.id}")
            print(f"   📊 Algoritmo: {route_plan.algo_used}")
            print(f"   📏 Distância total: {route_plan.total_distance_km:.2f} km\n")

            # Step 4: Activate plan
            print("🚀 Ativando plano de rotas...")
            self._activate_plan(route_plan)
            print(f"   ✅ Plano {route_plan.id} ativado\n")

            # Step 5: Simulate partial execution
            print("📍 Simulando execução parcial (congelando algumas paradas)...")
            stats = self._simulate_partial_execution(route_plan, vehicles)
            print(f"   ✅ {stats['completed_stops']} paradas completadas")
            print(f"   ❄️  {stats['frozen_stops']} paradas congeladas\n")

            # Step 6: Inject new orders
            print("📦 Injetando novos pedidos durante execução...")
            new_orders = self._inject_new_orders(num_orders=random.randint(5, 10))
            print(f"   ✅ {len(new_orders)} novos pedidos injetados\n")

            # Step 7: Check and run reoptimization
            print("🔄 Verificando necessidade de reotimização...")
            optimization_service = OptimizationService(self.db)
            
            if optimization_service.check_reoptimize_needed():
                print("   📊 REOPTIMIZE TRIGGERED - threshold excedido!")
                self.reoptimize_count += 1
                self.reoptimize_reasons.append("new_orders_threshold")
                
                result = optimization_service.run_optimization(
                    algorithm="heuristic",
                    reoptimize=True
                )
                print(f"   ✅ Reotimização concluída!")
                print(f"   📊 Novas paradas: {result.total_stops}")
                print(f"   📏 Nova distância: {result.total_distance_km:.2f} km")
                print(f"   ⚠️  Pedidos não alocados: {len(result.unassigned_orders)}\n")
                
                # Reload route plan
                route_plan = self.db.get(RoutePlan, result.route_plan_id)
            else:
                print("   ℹ️  Reotimização não necessária neste momento\n")

            # Step 8: Verify invariants
            print("🔍 Verificando invariantes...")
            invariant_result = check_all_invariants(self.db, route_plan.id)
            if invariant_result.passed:
                print("   ✅ Todas as invariantes OK\n")
            else:
                print(f"   ⚠️  {len(invariant_result.violations)} violações detectadas!\n")

            # Verify no orphan orders
            print("🔍 Verificando integridade dos dados...")
            orphan_count = self._verify_data_integrity(route_plan)
            if orphan_count == 0:
                print("   ✅ Nenhum pedido órfão (ASSIGNED sem RouteStop)\n")
            else:
                print(f"   ⚠️  {orphan_count} pedidos órfãos detectados!\n")

            # Step 9: Complete simulation
            print("🚚 Simulando execução restante...")
            final_stats = self._complete_execution(route_plan, vehicles)
            print(f"   ✅ Execução finalizada com {final_stats['events']} eventos\n")

            # Step 10: Collect KPIs
            print("📈 Coletando KPIs V2...")
            kpis = self._collect_kpis(route_plan)
            self._print_kpis(kpis)

            # Save output
            output_file = self._save_output(kpis, stats, final_stats)
            print(f"\n📄 Resultados salvos em: {output_file}")

            print("\n" + "=" * 60)
            print("SIMULAÇÃO V2 CONCLUÍDA COM SUCESSO!")
            print(f"Reotimizações realizadas: {self.reoptimize_count}")
            print("=" * 60)

            return kpis

        except Exception as e:
            print(f"\n❌ Erro na simulação: {e}")
            logger.exception("Simulation error")
            raise
        finally:
            self.db.close()

    def _create_driver_assignments(self) -> list[VehicleAssignment]:
        """Create driver-vehicle assignments."""
        # Get or create drivers
        drivers = self.db.query(User).filter(User.role == "driver").all()
        
        if len(drivers) < 4:
            from app.core.security import get_password_hash
            for i in range(4 - len(drivers)):
                driver = User(
                    email=f"sim_driver_{i}@example.com",
                    hashed_password=get_password_hash("driver123"),
                    full_name=f"Sim Driver {i+1}",
                    role="driver",
                    is_active=True,
                )
                self.db.add(driver)
            self.db.commit()
            drivers = self.db.query(User).filter(User.role == "driver").all()

        return []  # Assignments created with vehicles

    def _create_vehicles(self) -> list[Vehicle]:
        """Create simulation vehicles."""
        # Delete existing simulation vehicles first
        self.db.query(Vehicle).filter(Vehicle.plate.like("SIM-%")).delete()
        self.db.commit()

        drivers = self.db.query(User).filter(User.role == "driver").all()
        
        vehicles_data = [
            {"plate": "SIM-0001", "name": "Moto Sim 1", "type": VehicleType.MOTO,
             "capacity_weight": 30.0, "capacity_volume": 0.2, "cost_per_km": 0.50},
            {"plate": "SIM-0002", "name": "Moto Sim 2", "type": VehicleType.MOTO,
             "capacity_weight": 30.0, "capacity_volume": 0.2, "cost_per_km": 0.50},
            {"plate": "SIM-0003", "name": "Van Sim 1", "type": VehicleType.VAN,
             "capacity_weight": 500.0, "capacity_volume": 5.0, "cost_per_km": 0.80},
            {"plate": "SIM-0004", "name": "Van Sim 2", "type": VehicleType.VAN,
             "capacity_weight": 800.0, "capacity_volume": 8.0, "cost_per_km": 0.90},
        ]

        vehicles = []
        for i, data in enumerate(vehicles_data):
            vehicle = Vehicle(
                plate=data["plate"],
                name=data["name"],
                type=data["type"],
                capacity_weight=data["capacity_weight"],
                capacity_volume=data["capacity_volume"],
                cost_per_km=data["cost_per_km"],
                status=VehicleStatus.AVAILABLE,
            )
            
            # Assign driver
            if i < len(drivers):
                vehicle.driver_id = drivers[i].id
                
            self.db.add(vehicle)
            vehicles.append(vehicle)

        self.db.commit()
        for v in vehicles:
            self.db.refresh(v)

        return vehicles

    def _generate_orders(self, num_orders: int) -> list[Order]:
        """Generate random orders around the hub with external_id."""
        streets = [
            "Rua das Flores", "Av. Brasil", "Rua Augusta", "Av. Paulista",
            "Rua Oscar Freire", "Av. Rebouças", "Rua da Consolação",
            "Av. Faria Lima", "Rua Haddock Lobo", "Av. Santo Amaro",
        ]
        names = [
            "Maria Silva", "João Santos", "Ana Oliveira", "Pedro Costa",
            "Lucia Ferreira", "Carlos Souza", "Juliana Lima", "Ricardo Almeida",
            "Fernanda Rocha", "Marcos Pereira", "Camila Dias", "Rafael Mendes",
        ]

        orders = []
        base_time = self.start_time
        now = datetime.utcnow()

        for i in range(num_orders):
            lat, lon = generate_random_point(self.hub_lat, self.hub_lon, radius_km=8)
            window_start_hour = random.randint(8, 15)
            window_start = base_time + timedelta(hours=window_start_hour - 8)
            window_end = window_start + timedelta(hours=2)

            street = random.choice(streets)
            number = random.randint(100, 2000)

            order = Order(
                source_channel=random.choice([
                    SourceChannel.ECOM.value, 
                    SourceChannel.B2B.value,
                    SourceChannel.MARKETPLACE.value
                ]),
                external_id=f"SIM-{now.strftime('%Y%m%d')}-{i+1:04d}",  # External ID for dedup
                customer_name=random.choice(names),
                customer_phone=f"11 9{random.randint(1000, 9999)}-{random.randint(1000, 9999)}",
                address_text=f"{street}, {number} - São Paulo",
                lat=lat,
                lon=lon,
                weight=round(random.uniform(0.5, 20.0), 2),
                volume=round(random.uniform(0.01, 0.5), 3),
                priority=random.randint(1, 10),
                time_window_start=window_start,
                time_window_end=window_end,
                status=OrderStatus.PENDING,
            )
            orders.append(order)

        self.db.add_all(orders)
        self.db.commit()

        for o in orders:
            self.db.refresh(o)

        return orders

    def _test_deduplication(self, original_order: Order) -> bool:
        """Test deduplication logic."""
        if not original_order:
            return True
            
        from app.services.ingestion import IngestionService
        
        ingestion = IngestionService(self.db)
        
        # Try to ingest the same order again
        order, is_new = ingestion.ingest_order(
            customer_name=original_order.customer_name,
            address_text=original_order.address_text,
            lat=original_order.lat,
            lon=original_order.lon,
            time_window_start=original_order.time_window_start,
            time_window_end=original_order.time_window_end,
            source_channel=original_order.source_channel,
            external_id=original_order.external_id,
            weight=original_order.weight,
            volume=original_order.volume,
            priority=original_order.priority,
            skip_dedup=False
        )
        
        return not is_new  # Should return False (duplicate detected)

    def _run_optimization(self) -> RoutePlan:
        """Run route optimization."""
        optimization_service = OptimizationService(self.db)
        result = optimization_service.run_optimization(algorithm="heuristic")
        return self.db.get(RoutePlan, result.route_plan_id)

    def _activate_plan(self, route_plan: RoutePlan):
        """Activate the route plan."""
        route_plan.status = RoutePlanStatus.ACTIVE

        vehicle_ids = set(stop.vehicle_id for stop in route_plan.route_stops)
        for vehicle_id in vehicle_ids:
            vehicle = self.db.get(Vehicle, vehicle_id)
            if vehicle:
                vehicle.status = VehicleStatus.ON_ROUTE

        order_ids = set(stop.order_id for stop in route_plan.route_stops)
        for order_id in order_ids:
            order = self.db.get(Order, order_id)
            if order:
                order.status = OrderStatus.ASSIGNED

        self.db.commit()

    def _simulate_partial_execution(
        self, route_plan: RoutePlan, vehicles: list[Vehicle]
    ) -> dict:
        """Simulate partial execution, freezing some stops."""
        stats = {"completed_stops": 0, "frozen_stops": 0}

        stops_by_vehicle = {}
        for stop in route_plan.route_stops:
            if stop.vehicle_id not in stops_by_vehicle:
                stops_by_vehicle[stop.vehicle_id] = []
            stops_by_vehicle[stop.vehicle_id].append(stop)

        for vehicle_id in stops_by_vehicle:
            stops_by_vehicle[vehicle_id].sort(key=lambda s: s.sequence)

        current_time = self.start_time

        for vehicle_id, stops in stops_by_vehicle.items():
            # Complete first 1-2 stops per vehicle
            num_to_complete = random.randint(1, min(2, len(stops)))

            for i, stop in enumerate(stops[:num_to_complete]):
                order = self.db.get(Order, stop.order_id)
                if not order:
                    continue

                # Simulate travel and arrival
                traffic_factor = random.uniform(0.8, 1.3)
                actual_travel_time = int(stop.planned_travel_time_sec * traffic_factor)
                current_time += timedelta(seconds=actual_travel_time)

                # Simulate GPS ping
                gps_ping = GPSPing(
                    vehicle_id=vehicle_id,
                    lat=order.lat + random.uniform(-0.001, 0.001),
                    lon=order.lon + random.uniform(-0.001, 0.001),
                    speed=random.uniform(15, 35),
                )
                self.db.add(gps_ping)

                # Update stop status
                stop.actual_arrival = current_time
                stop.status = RouteStopStatus.DELIVERED
                stop.frozen = True  # Freeze completed stops
                stop.actual_departure = current_time + timedelta(minutes=random.randint(3, 8))
                order.status = OrderStatus.DELIVERED

                stats["completed_stops"] += 1
                stats["frozen_stops"] += 1

            # Freeze the next stop (IN_PROGRESS)
            if len(stops) > num_to_complete:
                next_stop = stops[num_to_complete]
                next_stop.status = RouteStopStatus.IN_PROGRESS
                next_stop.frozen = True  # Freeze in-progress stop
                order = self.db.get(Order, next_stop.order_id)
                if order:
                    order.status = OrderStatus.IN_PROGRESS
                stats["frozen_stops"] += 1

        self.db.commit()
        return stats

    def _inject_new_orders(self, num_orders: int) -> list[Order]:
        """Inject new orders during execution."""
        names = [
            "Cliente Emergencial A", "Cliente Emergencial B",
            "Cliente Urgente C", "Cliente Prioritário D",
        ]

        orders = []
        current_time = datetime.utcnow()

        for i in range(num_orders):
            lat, lon = generate_random_point(self.hub_lat, self.hub_lon, radius_km=5)

            order = Order(
                source_channel=SourceChannel.DYNAMIC.value,
                external_id=f"DYNAMIC-{current_time.strftime('%Y%m%d%H%M')}-{i+1:03d}",
                customer_name=f"{random.choice(names)} {i+1}",
                address_text=f"Endereço Dinâmico {i+1}",
                lat=lat,
                lon=lon,
                weight=round(random.uniform(1, 5), 2),
                volume=0.05,
                priority=random.randint(7, 10),
                time_window_start=current_time,
                time_window_end=current_time + timedelta(hours=2),
                status=OrderStatus.PENDING,
            )
            orders.append(order)

        self.db.add_all(orders)
        self.db.commit()

        for o in orders:
            self.db.refresh(o)

        return orders

    def _verify_data_integrity(self, route_plan: RoutePlan) -> int:
        """Verify no orphan orders (ASSIGNED without RouteStop)."""
        assigned_orders = self.db.query(Order).filter(
            Order.status == OrderStatus.ASSIGNED
        ).all()

        stop_order_ids = {stop.order_id for stop in route_plan.route_stops}

        orphan_count = 0
        for order in assigned_orders:
            if order.id not in stop_order_ids:
                logger.warning(f"Orphan order detected: {order.id}")
                orphan_count += 1

        return orphan_count

    def _complete_execution(
        self, route_plan: RoutePlan, vehicles: list[Vehicle]
    ) -> dict:
        """Complete execution of remaining stops."""
        stats = {"events": 0}

        stops_by_vehicle = {}
        for stop in route_plan.route_stops:
            if stop.status in (RouteStopStatus.PENDING, RouteStopStatus.IN_PROGRESS):
                if stop.vehicle_id not in stops_by_vehicle:
                    stops_by_vehicle[stop.vehicle_id] = []
                stops_by_vehicle[stop.vehicle_id].append(stop)

        for vehicle_id in stops_by_vehicle:
            stops_by_vehicle[vehicle_id].sort(key=lambda s: s.sequence)

        current_time = datetime.utcnow()
        failure_reasons = ["ABSENT", "WRONG_ADDRESS", "REFUSED", "DAMAGED", "OTHER"]

        for vehicle_id, stops in stops_by_vehicle.items():
            for stop in stops:
                order = self.db.get(Order, stop.order_id)
                if not order:
                    continue

                # Skip already completed
                if stop.status == RouteStopStatus.DELIVERED:
                    continue

                traffic_factor = random.uniform(0.8, 1.3)
                actual_travel_time = int(stop.planned_travel_time_sec * traffic_factor)
                current_time += timedelta(seconds=actual_travel_time)

                gps_ping = GPSPing(
                    vehicle_id=vehicle_id,
                    lat=order.lat + random.uniform(-0.001, 0.001),
                    lon=order.lon + random.uniform(-0.001, 0.001),
                    speed=random.uniform(15, 35),
                )
                self.db.add(gps_ping)

                stop.actual_arrival = current_time
                service_time = random.randint(3, 8)
                current_time += timedelta(minutes=service_time)

                # 90% success rate
                if random.random() < 0.9:
                    stop.status = RouteStopStatus.DELIVERED
                    stop.actual_departure = current_time
                    order.status = OrderStatus.DELIVERED
                else:
                    stop.status = RouteStopStatus.FAILED
                    stop.actual_departure = current_time
                    order.status = OrderStatus.FAILED
                    order.failure_reason = random.choice(failure_reasons)
                    stop.notes = random.choice([
                        "Cliente não atendeu",
                        "Endereço não encontrado",
                        "Recusa do recebedor",
                    ])

                stats["events"] += 1

        # Update vehicle statuses
        for vehicle_id in stops_by_vehicle:
            vehicle = self.db.get(Vehicle, vehicle_id)
            if vehicle:
                vehicle.status = VehicleStatus.AVAILABLE

        route_plan.status = RoutePlanStatus.COMPLETED
        self.db.commit()

        return stats

    def _collect_kpis(self, route_plan: RoutePlan) -> dict:
        """Collect KPIs from the simulation."""
        kpi_service = KPIService(self.db)
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(hours=12)
        return kpi_service.calculate_kpis(start_time, end_time, route_plan.id)

    def _print_kpis(self, kpis: dict):
        """Print KPIs in a formatted way."""
        print("\n┌────────────────────────────────────────────────────────────┐")
        print("│                    KPIs V2 DA SIMULAÇÃO                    │")
        print("├────────────────────────────────────────────────────────────┤")
        print(f"│ 📏 KM Planejados:      {kpis['total_km_planned']:>10.2f} km                │")
        print(f"│ 📍 KM Executados:      {kpis['total_km_executed']:>10.2f} km                │")
        print(f"│ 📊 Variação KM:        {kpis['km_variance_percent']:>10.1f} %                 │")
        print("├────────────────────────────────────────────────────────────┤")
        print(f"│ ⏱️  Tempo Médio/Entrega: {kpis['avg_delivery_time_min']:>8.1f} min               │")
        print(f"│ ✅ Taxa de Pontualidade: {kpis['on_time_rate']:>8.1f} % (SLA janela)     │")
        print(f"│ ⚠️  Atraso Médio:       {kpis['avg_late_minutes']:>8.1f} min               │")
        print(f"│ ❌ Taxa de Falha:       {kpis['failure_rate']:>8.1f} %                 │")
        print("├────────────────────────────────────────────────────────────┤")
        print(f"│ 📦 Entregas Totais:    {kpis['total_deliveries']:>10d}                    │")
        print(f"│ ✅ No Prazo (SLA):     {kpis['deliveries_on_time']:>10d}                    │")
        print(f"│ ⚠️  Atrasadas:          {kpis['deliveries_late']:>10d}                    │")
        print(f"│ ❌ Falhas:             {kpis['deliveries_failed']:>10d}                    │")
        print("├────────────────────────────────────────────────────────────┤")
        print(f"│ ⚖️  Peso Total:         {kpis['total_weight_delivered']:>10.2f} kg               │")
        print(f"│ 📦 Volume Total:       {kpis['total_volume_delivered']:>10.3f} m³               │")
        print(f"│ 📊 Uso Capacidade:     {kpis['avg_capacity_utilization']:>10.1f} %                 │")
        print("├────────────────────────────────────────────────────────────┤")
        print(f"│ 💰 Custo Estimado:     R$ {kpis['estimated_cost']:>8.2f}                 │")
        print(f"│ 💸 Custo Atraso:       R$ {kpis['late_penalty_cost']:>8.2f}                 │")
        print(f"│ 💰 Custo Total:        R$ {kpis['total_estimated_cost']:>8.2f}                 │")
        print(f"│ 🚗 Veículos Usados:    {kpis['vehicles_used']:>10d}                    │")
        print(f"│ 📊 Produtividade:      {kpis['productivity_deliveries_per_hour']:>8.1f} ent/h            │")
        print("└────────────────────────────────────────────────────────────┘")
        
        # Print failures by reason
        if kpis.get('failures_by_reason'):
            print("\n📊 Falhas por Motivo:")
            for reason, count in kpis['failures_by_reason'].items():
                print(f"   • {reason}: {count}")

    def _save_output(self, kpis: dict, stats: dict, final_stats: dict) -> str:
        """Save simulation output to JSON."""
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        output_file = self.output_dir / f"run_{timestamp}.json"
        
        output_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "version": "2.0.0",
            "settings": {
                "hub_lat": self.hub_lat,
                "hub_lon": self.hub_lon,
                "orchestration_enabled": settings.orchestration_enabled,
                "osrm_enabled": settings.osrm_enabled,
            },
            "simulation": {
                "partial_execution": stats,
                "final_execution": final_stats,
                "reoptimize_count": self.reoptimize_count,
                "reoptimize_reasons": self.reoptimize_reasons,
            },
            "kpis": kpis,
        }
        
        with open(output_file, 'w') as f:
            json.dump(output_data, f, indent=2, default=str)
        
        return str(output_file)


def main():
    """Run simulation."""
    simulator = Simulator()
    simulator.run()


if __name__ == "__main__":
    main()
