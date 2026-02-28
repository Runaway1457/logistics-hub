import React, { useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

// Fix for default marker icons in Leaflet with bundlers
delete (L.Icon.Default.prototype as any)._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-icon-2x.png',
  iconUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-icon.png',
  shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-shadow.png',
});

// Custom icons
const hubIcon = L.divIcon({
  className: 'custom-marker hub-marker',
  html: `<div style="background: #dc2626; width: 32px; height: 32px; border-radius: 50%; display: flex; align-items: center; justify-content: center; color: white; font-weight: bold; font-size: 14px; box-shadow: 0 2px 6px rgba(0,0,0,0.3);">H</div>`,
  iconSize: [32, 32],
  iconAnchor: [16, 16],
});

const stopIcon = (sequence: number, status: string) => {
  const colors: Record<string, string> = {
    PENDING: '#3b82f6',
    IN_PROGRESS: '#f59e0b',
    DELIVERED: '#22c55e',
    FAILED: '#ef4444',
  };
  const color = colors[status] || '#3b82f6';
  
  return L.divIcon({
    className: 'custom-marker stop-marker',
    html: `<div style="background: ${color}; width: 28px; height: 28px; border-radius: 50%; display: flex; align-items: center; justify-content: center; color: white; font-weight: bold; font-size: 12px; box-shadow: 0 2px 4px rgba(0,0,0,0.2);">${sequence}</div>`,
    iconSize: [28, 28],
    iconAnchor: [14, 14],
  });
};

interface Stop {
  id: string;
  sequence: number;
  order_id: string;
  order_customer_name: string;
  order_address: string;
  order_lat: number;
  order_lon: number;
  planned_arrival: string;
  planned_departure: string;
  status: string;
  frozen: boolean;
}

interface VehicleRoute {
  vehicle_id: string;
  vehicle_name: string;
  vehicle_plate: string;
  stops: Stop[];
  total_distance_km: number;
  estimated_cost: number;
}

interface MapProps {
  vehicles: VehicleRoute[];
  hubLat: number;
  hubLon: number;
  selectedVehicleId?: string;
  onSelectVehicle?: (vehicleId: string) => void;
  onSelectStop?: (stop: Stop) => void;
}

export const RouteMap: React.FC<MapProps> = ({
  vehicles,
  hubLat,
  hubLon,
  selectedVehicleId,
  onSelectVehicle,
  onSelectStop,
}) => {
  const mapRef = useRef<L.Map | null>(null);
  const mapContainerRef = useRef<HTMLDivElement>(null);
  const markersRef = useRef<L.Marker[]>([]);
  const polylinesRef = useRef<L.Polyline[]>([]);

  // Initialize map
  useEffect(() => {
    if (!mapContainerRef.current || mapRef.current) return;

    mapRef.current = L.map(mapContainerRef.current, {
      center: [hubLat, hubLon],
      zoom: 13,
      layers: [
        L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
          attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
        }),
      ],
    });

    // Add hub marker
    L.marker([hubLat, hubLon], { icon: hubIcon })
      .addTo(mapRef.current)
      .bindPopup('<b>Hub de Distribuição</b>');

    return () => {
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
      }
    };
  }, [hubLat, hubLon]);

  // Update markers and routes when vehicles change
  useEffect(() => {
    if (!mapRef.current) return;

    // Clear existing markers and polylines
    markersRef.current.forEach(m => m.remove());
    polylinesRef.current.forEach(p => p.remove());
    markersRef.current = [];
    polylinesRef.current = [];

    let routePoints: L.LatLngExpression[] = [[hubLat, hubLon]];

    vehicles.forEach((vehicle) => {
      const isSelected = selectedVehicleId === vehicle.vehicle_id;
      const routeColor = isSelected ? '#8b5cf6' : '#6b7280';
      
      // Create route line
      const vehicleRoutePoints: L.LatLngExpression[] = [[hubLat, hubLon]];
      
      vehicle.stops.forEach((stop) => {
        // Add marker for each stop
        const marker = L.marker([stop.order_lat, stop.order_lon], {
          icon: stopIcon(stop.sequence, stop.status),
          opacity: isSelected ? 1 : 0.6,
        })
          .addTo(mapRef.current!)
          .bindPopup(`
            <b>Parada ${stop.sequence}</b><br/>
            Cliente: ${stop.order_customer_name}<br/>
            Endereço: ${stop.order_address}<br/>
            Status: ${stop.status}<br/>
            Previsão: ${new Date(stop.planned_arrival).toLocaleTimeString('pt-BR')}
          `);

        marker.on('click', () => {
          if (onSelectStop) {
            onSelectStop(stop);
          }
        });

        markersRef.current.push(marker);
        vehicleRoutePoints.push([stop.order_lat, stop.order_lon]);
        routePoints.push([stop.order_lat, stop.order_lon]);
      });

      // Add return to hub
      vehicleRoutePoints.push([hubLat, hubLon]);

      // Draw polyline
      const polyline = L.polyline(vehicleRoutePoints, {
        color: routeColor,
        weight: isSelected ? 4 : 2,
        opacity: isSelected ? 0.8 : 0.4,
        dashArray: isSelected ? undefined : '5, 10',
      }).addTo(mapRef.current!);

      polyline.on('click', () => {
        if (onSelectVehicle) {
          onSelectVehicle(vehicle.vehicle_id);
        }
      });

      polylinesRef.current.push(polyline);
    });

    // Fit bounds if there are stops
    if (routePoints.length > 2) {
      const bounds = L.latLngBounds(routePoints);
      mapRef.current.fitBounds(bounds, { padding: [50, 50] });
    }
  }, [vehicles, selectedVehicleId, hubLat, hubLon, onSelectStop, onSelectVehicle]);

  return (
    <div 
      ref={mapContainerRef} 
      style={{ height: '100%', width: '100%', minHeight: '400px' }}
      className="rounded-lg overflow-hidden"
    />
  );
};

export default RouteMap;
