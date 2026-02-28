import { useQuery, useMutation } from 'react-query'
import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  MapPin,
  Navigation,
  CheckCircle,
  XCircle,
  Clock,
  Truck,
  LogOut,
  AlertTriangle,
} from 'lucide-react'
import { routesApi, vehiclesApi } from '../services/api'
import { useAuth } from '../contexts/AuthContext'

export default function DriverApp() {
  const navigate = useNavigate()
  const { user, logout } = useAuth()
  const [currentStopIndex, setCurrentStopIndex] = useState(0)
  const [gpsEnabled, setGpsEnabled] = useState(false)
  const [showFailureModal, setShowFailureModal] = useState(false)
  const [failureReason, setFailureReason] = useState('')

  const { data: activeRoute, isLoading, refetch } = useQuery('driver-route', () =>
    routesApi.getActive().then((r) => r.data)
  )

  // Get driver's vehicle/route
  const driverRoute = activeRoute?.vehicles.find((v: any) =>
    v.stops.some((s: any) => s.status === 'PENDING' || s.status === 'IN_PROGRESS')
  )

  const pendingStops = driverRoute?.stops.filter(
    (s: any) => s.status === 'PENDING' || s.status === 'IN_PROGRESS'
  ) || []

  const currentStop = pendingStops[currentStopIndex] || pendingStops[0]

  const eventMutation = useMutation(
    (data: { event_type: 'ROUTE_STARTED' | 'ARRIVED' | 'DELIVERED' | 'FAILED' | 'NOTE'; notes?: string }) =>
      routesApi.createEvent(activeRoute.route_plan_id, {
        vehicle_id: driverRoute?.vehicle_id,
        order_id: currentStop?.order_id,
        ...data,
      }),
    {
      onSuccess: () => {
        refetch()
        setShowFailureModal(false)
        setFailureReason('')
      },
    }
  )

  // GPS Ping simulation
  useEffect(() => {
    let interval: ReturnType<typeof setInterval>

    if (gpsEnabled && driverRoute?.vehicle_id) {
      interval = setInterval(() => {
        // Simulate GPS ping with current stop location or random nearby
        const baseLat = currentStop?.order_lat || -23.5505
        const baseLon = currentStop?.order_lon || -46.6333
        const lat = baseLat + (Math.random() - 0.5) * 0.001
        const lon = baseLon + (Math.random() - 0.5) * 0.001

        vehiclesApi.sendGps({
          vehicle_id: driverRoute.vehicle_id,
          lat,
          lon,
          speed: Math.random() * 30 + 10,
        }).catch(console.error)
      }, 60000) // Every minute
    }

    return () => {
      if (interval) clearInterval(interval)
    }
  }, [gpsEnabled, driverRoute?.vehicle_id, currentStop])

  const handleStartRoute = () => {
    setGpsEnabled(true)
    eventMutation.mutate({ event_type: 'ROUTE_STARTED' })
  }

  const handleArrived = () => {
    eventMutation.mutate({ event_type: 'ARRIVED' })
  }

  const handleDelivered = () => {
    eventMutation.mutate({ event_type: 'DELIVERED' })
    if (currentStopIndex < pendingStops.length - 1) {
      setCurrentStopIndex(currentStopIndex + 1)
    }
  }

  const handleFailed = () => {
    setShowFailureModal(true)
  }

  const confirmFailure = () => {
    eventMutation.mutate({
      event_type: 'FAILED',
      notes: failureReason,
    })
    if (currentStopIndex < pendingStops.length - 1) {
      setCurrentStopIndex(currentStopIndex + 1)
    }
  }

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'DELIVERED':
        return 'bg-green-500'
      case 'IN_PROGRESS':
        return 'bg-blue-500'
      case 'FAILED':
        return 'bg-red-500'
      default:
        return 'bg-gray-300'
    }
  }

  if (isLoading) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600"></div>
      </div>
    )
  }

  // No active route
  if (!activeRoute || !driverRoute) {
    return (
      <div className="min-h-screen bg-gray-50 p-4">
        <div className="flex justify-between items-center mb-6">
          <div>
            <p className="text-sm text-gray-500">Bem-vindo</p>
            <p className="font-semibold">{user?.full_name || 'Motorista'}</p>
          </div>
          <button
            onClick={handleLogout}
            className="p-2 text-gray-400 hover:text-gray-600"
          >
            <LogOut className="w-5 h-5" />
          </button>
        </div>

        <div className="card text-center py-12">
          <Truck className="w-16 h-16 text-gray-300 mx-auto mb-4" />
          <p className="text-gray-500 text-lg">Nenhuma rota atribuída</p>
          <p className="text-sm text-gray-400 mt-2">
            Aguarde o dispatcher criar e ativar uma rota
          </p>
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <div className="bg-primary-600 text-white p-4 sticky top-0 z-10">
        <div className="flex justify-between items-center">
          <div>
            <p className="text-sm opacity-80">{driverRoute.vehicle_plate}</p>
            <p className="font-semibold">{driverRoute.vehicle_name}</p>
          </div>
          <div className="flex items-center gap-2">
            {gpsEnabled && (
              <span className="flex items-center gap-1 text-xs bg-green-500 px-2 py-1 rounded-full">
                <span className="w-2 h-2 bg-white rounded-full animate-pulse"></span>
                GPS Ativo
              </span>
            )}
            <button
              onClick={handleLogout}
              className="p-2 hover:bg-primary-700 rounded-lg"
            >
              <LogOut className="w-5 h-5" />
            </button>
          </div>
        </div>
      </div>

      {/* Progress */}
      <div className="p-4 bg-white border-b">
        <div className="flex items-center justify-between mb-2">
          <span className="text-sm text-gray-500">Progresso da Rota</span>
          <span className="text-sm font-medium">
            {driverRoute.stops.filter((s: any) => s.status === 'DELIVERED').length} / {driverRoute.stops.length}
          </span>
        </div>
        <div className="h-2 bg-gray-200 rounded-full overflow-hidden">
          <div
            className="h-full bg-green-500 transition-all duration-300"
            style={{
              width: `${
                (driverRoute.stops.filter((s: any) => s.status === 'DELIVERED').length /
                  driverRoute.stops.length) *
                100
              }%`,
            }}
          />
        </div>
      </div>

      {/* Current Stop */}
      {currentStop && (
        <div className="p-4">
          <div className="card">
            <div className="flex items-start gap-4 mb-4">
              <div className="w-12 h-12 rounded-full bg-primary-100 text-primary-700 flex items-center justify-center font-bold text-lg">
                {currentStop.sequence}
              </div>
              <div className="flex-1">
                <h2 className="font-semibold text-lg text-gray-900">
                  {currentStop.order_customer_name}
                </h2>
                <div className="flex items-center gap-2 mt-1">
                  <Clock className="w-4 h-4 text-gray-400" />
                  <span className="text-sm text-gray-500">
                    {new Date(currentStop.planned_arrival).toLocaleTimeString('pt-BR', {
                      hour: '2-digit',
                      minute: '2-digit',
                    })}
                    {' - '}
                    {new Date(currentStop.planned_departure).toLocaleTimeString('pt-BR', {
                      hour: '2-digit',
                      minute: '2-digit',
                    })}
                  </span>
                </div>
              </div>
            </div>

            <div className="space-y-3 mb-4">
              <div className="flex items-start gap-3 p-3 bg-gray-50 rounded-lg">
                <MapPin className="w-5 h-5 text-red-500 flex-shrink-0 mt-0.5" />
                <div>
                  <p className="font-medium text-gray-900">Endereço</p>
                  <p className="text-sm text-gray-600">{currentStop.order_address}</p>
                </div>
              </div>

              {/* Open Maps Button */}
              <a
                href={`https://www.google.com/maps/dir/?api=1&destination=${currentStop.order_lat},${currentStop.order_lon}`}
                target="_blank"
                rel="noopener noreferrer"
                className="btn btn-primary w-full flex items-center justify-center gap-2"
              >
                <Navigation className="w-5 h-5" />
                Abrir no Google Maps
              </a>
            </div>

            {/* Action Buttons */}
            <div className="grid grid-cols-2 gap-3">
              {currentStop.status === 'PENDING' && (
                <>
                  <button
                    onClick={handleStartRoute}
                    disabled={eventMutation.isLoading}
                    className="btn btn-primary col-span-2 flex items-center justify-center gap-2"
                  >
                    <Navigation className="w-5 h-5" />
                    Iniciar Rota
                  </button>
                  <button
                    onClick={handleArrived}
                    disabled={eventMutation.isLoading}
                    className="btn btn-secondary col-span-2 flex items-center justify-center gap-2"
                  >
                    <MapPin className="w-5 h-5" />
                    Cheguei
                  </button>
                </>
              )}

              {currentStop.status === 'IN_PROGRESS' && (
                <>
                  <button
                    onClick={handleDelivered}
                    disabled={eventMutation.isLoading}
                    className="btn btn-success flex items-center justify-center gap-2"
                  >
                    <CheckCircle className="w-5 h-5" />
                    Entregue
                  </button>
                  <button
                    onClick={handleFailed}
                    disabled={eventMutation.isLoading}
                    className="btn btn-danger flex items-center justify-center gap-2"
                  >
                    <XCircle className="w-5 h-5" />
                    Falhou
                  </button>
                </>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Stops List */}
      <div className="p-4 pt-0">
        <h3 className="font-semibold text-gray-700 mb-3">Próximas Paradas</h3>
        <div className="space-y-2">
          {pendingStops.slice(1, 5).map((stop: any) => (
            <div
              key={stop.id}
              className="flex items-center gap-3 p-3 bg-white rounded-lg border"
            >
              <div
                className={`w-8 h-8 rounded-full ${getStatusColor(
                  stop.status
                )} flex items-center justify-center text-white text-sm font-medium`}
              >
                {stop.sequence}
              </div>
              <div className="flex-1 min-w-0">
                <p className="font-medium text-gray-900 truncate">
                  {stop.order_customer_name}
                </p>
                <p className="text-sm text-gray-500 truncate">
                  {stop.order_address}
                </p>
              </div>
              <div className="text-right text-sm">
                <p className="text-gray-600">
                  {new Date(stop.planned_arrival).toLocaleTimeString('pt-BR', {
                    hour: '2-digit',
                    minute: '2-digit',
                  })}
                </p>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Failure Modal */}
      {showFailureModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-lg max-w-sm w-full p-4">
            <div className="flex items-center gap-3 mb-4">
              <div className="w-10 h-10 rounded-full bg-red-100 flex items-center justify-center">
                <AlertTriangle className="w-5 h-5 text-red-600" />
              </div>
              <h3 className="font-semibold text-lg">Reportar Falha</h3>
            </div>

            <div className="mb-4">
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Motivo da Falha
              </label>
              <textarea
                value={failureReason}
                onChange={(e) => setFailureReason(e.target.value)}
                className="input"
                rows={3}
                placeholder="Ex: Cliente não atendeu, endereço incorreto..."
              />
            </div>

            <div className="flex gap-3">
              <button
                onClick={() => setShowFailureModal(false)}
                className="btn btn-secondary flex-1"
              >
                Cancelar
              </button>
              <button
                onClick={confirmFailure}
                disabled={eventMutation.isLoading || !failureReason}
                className="btn btn-danger flex-1"
              >
                Confirmar
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
