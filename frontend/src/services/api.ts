import axios from 'axios'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const api = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Request interceptor
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// Response interceptor
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('token')
      localStorage.removeItem('user')
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

// Types
export interface Order {
  id: string
  source_channel: string
  customer_name: string
  customer_phone?: string
  address_text: string
  lat: number
  lon: number
  weight: number
  volume: number
  priority: number
  time_window_start: string
  time_window_end: string
  status: 'PENDING' | 'ASSIGNED' | 'IN_PROGRESS' | 'DELIVERED' | 'FAILED'
  notes?: string
  created_at: string
  updated_at?: string
}

export interface Vehicle {
  id: string
  plate: string
  name: string
  type: 'MOTO' | 'VAN' | 'TRUCK'
  capacity_weight: number
  capacity_volume: number
  cost_per_km: number
  status: 'AVAILABLE' | 'ON_ROUTE' | 'MAINTENANCE' | 'OFFLINE'
  driver_id?: string
  current_lat?: number
  current_lon?: number
  created_at: string
  updated_at?: string
}

export interface RouteStop {
  id: string
  vehicle_id: string
  order_id: string
  sequence: number
  planned_arrival: string
  planned_departure: string
  planned_distance_from_prev_km: number
  planned_travel_time_sec: number
  status: 'PENDING' | 'IN_PROGRESS' | 'DELIVERED' | 'FAILED' | 'SKIPPED'
  frozen: boolean
  order?: Order
  vehicle?: Vehicle
}

export interface RoutePlan {
  id: string
  algo_used: string
  status: 'PLANNED' | 'ACTIVE' | 'COMPLETED' | 'CANCELLED'
  hub_lat: number
  hub_lon: number
  total_distance_km: number
  total_time_sec: number
  created_at: string
}

export interface VehicleRoute {
  vehicle_id: string
  vehicle_name: string
  vehicle_plate: string
  vehicle_type: string
  stops: RouteStop[]
  total_distance_km: number
  total_time_sec: number
  estimated_cost: number
}

export interface RoutesByVehicle {
  route_plan_id: string
  route_plan_status: string
  created_at: string
  vehicles: VehicleRoute[]
  total_distance_km: number
  total_time_sec: number
}

export interface KPIDashboard {
  pending_orders: number
  in_progress_orders: number
  completed_orders: number
  failed_orders: number
  today_deliveries: number
  today_on_time_rate: number
  today_km_executed: number
  today_estimated_cost: number
  vehicles_available: number
  vehicles_on_route: number
  vehicles_maintenance: number
  active_route_plan_id?: string
  active_route_plan_status?: string
}

// API Functions
export const ordersApi = {
  list: (params?: { status?: string; skip?: number; limit?: number }) =>
    api.get('/api/v1/orders', { params }),

  get: (id: string) =>
    api.get(`/api/v1/orders/${id}`),

  create: (data: Partial<Order>) =>
    api.post('/api/v1/orders', data),

  update: (id: string, data: Partial<Order>) =>
    api.put(`/api/v1/orders/${id}`, data),

  delete: (id: string) =>
    api.delete(`/api/v1/orders/${id}`),

  uploadCsv: (file: File) => {
    const formData = new FormData()
    formData.append('file', file)
    return api.post('/api/v1/orders/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
  },
}

export const vehiclesApi = {
  list: (params?: { status?: string }) =>
    api.get('/api/v1/vehicles', { params }),

  get: (id: string) =>
    api.get(`/api/v1/vehicles/${id}`),

  create: (data: Partial<Vehicle>) =>
    api.post('/api/v1/vehicles', data),

  update: (id: string, data: Partial<Vehicle>) =>
    api.put(`/api/v1/vehicles/${id}`, data),

  sendGps: (data: { vehicle_id: string; lat: number; lon: number; speed?: number }) =>
    api.post('/api/v1/vehicles/gps/ping', data),
}

export const routesApi = {
  optimize: (data: {
    order_ids?: string[]
    vehicle_ids?: string[]
    algo?: string
    reoptimize?: boolean
  }) => api.post('/api/v1/routes/optimize/run', data),

  list: () =>
    api.get('/api/v1/routes'),

  get: (id: string) =>
    api.get(`/api/v1/routes/${id}`),

  getActive: () =>
    api.get('/api/v1/routes/active'),

  activate: (id: string) =>
    api.post(`/api/v1/routes/${id}/activate`),

  createEvent: (routePlanId: string, data: {
    vehicle_id: string
    order_id?: string
    event_type: 'ROUTE_STARTED' | 'ARRIVED' | 'DELIVERED' | 'FAILED' | 'NOTE'
    lat?: number
    lon?: number
    notes?: string
  }) => api.post(`/api/v1/routes/${routePlanId}/events`, data),
}

export const kpisApi = {
  getDashboard: () =>
    api.get<KPIDashboard>('/api/v1/kpis/dashboard'),

  getKpis: (start: string, end: string) =>
    api.get('/api/v1/kpis', { params: { start, end } }),
}

export default api
