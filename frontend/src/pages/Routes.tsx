import { useQuery, useMutation, useQueryClient } from 'react-query'
import { useState } from 'react'
import { Route, Play, RefreshCw, Clock } from 'lucide-react'
import { routesApi } from '../services/api'

export default function RoutesPage() {
  const queryClient = useQueryClient()
  const [isOptimizing, setIsOptimizing] = useState(false)

  const { data: activeRoute, isLoading: loadingActive } = useQuery('active-route', () =>
    routesApi.getActive().then((r) => r.data)
  )

  const { data: routesHistory } = useQuery('routes-history', () =>
    routesApi.list().then((r) => r.data)
  )

  const optimizeMutation = useMutation(
    () => routesApi.optimize({ algo: 'heuristic' }),
    {
      onMutate: () => setIsOptimizing(true),
      onSuccess: () => {
        queryClient.invalidateQueries('active-route')
        queryClient.invalidateQueries('routes-history')
        setIsOptimizing(false)
      },
      onError: () => setIsOptimizing(false),
    }
  )

  const activateMutation = useMutation(
    (routePlanId: string) => routesApi.activate(routePlanId),
    {
      onSuccess: () => {
        queryClient.invalidateQueries('active-route')
      },
    }
  )

  const reoptimizeMutation = useMutation(
    () => routesApi.optimize({ algo: 'heuristic', reoptimize: true }),
    {
      onMutate: () => setIsOptimizing(true),
      onSuccess: () => {
        queryClient.invalidateQueries('active-route')
        setIsOptimizing(false)
      },
      onError: () => setIsOptimizing(false),
    }
  )

  if (loadingActive) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600"></div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Actions */}
      <div className="card">
        <div className="flex flex-wrap gap-3">
          {!activeRoute ? (
            <button
              onClick={() => optimizeMutation.mutate()}
              disabled={isOptimizing}
              className="btn btn-primary flex items-center gap-2"
            >
              {isOptimizing ? (
                <RefreshCw className="w-4 h-4 animate-spin" />
              ) : (
                <Route className="w-4 h-4" />
              )}
              Otimizar Rotas
            </button>
          ) : (
            <>
              {activeRoute.route_plan_status === 'PLANNED' && (
                <button
                  onClick={() => activateMutation.mutate(activeRoute.route_plan_id)}
                  className="btn btn-success flex items-center gap-2"
                >
                  <Play className="w-4 h-4" />
                  Ativar Plano
                </button>
              )}
              {activeRoute.route_plan_status === 'ACTIVE' && (
                <button
                  onClick={() => reoptimizeMutation.mutate()}
                  disabled={isOptimizing}
                  className="btn btn-secondary flex items-center gap-2"
                >
                  <RefreshCw className="w-4 h-4" />
                  Reotimizar
                </button>
              )}
            </>
          )}
        </div>
      </div>

      {/* Active Route */}
      {activeRoute && (
        <div className="card">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold flex items-center gap-2">
              <Route className="w-5 h-5" />
              Plano de Rotas Ativo
            </h3>
            <span
              className={`badge ${
                activeRoute.route_plan_status === 'ACTIVE'
                  ? 'badge-in_progress'
                  : 'badge-pending'
              }`}
            >
              {activeRoute.route_plan_status}
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
            <div className="text-center p-3 bg-gray-50 rounded-lg">
              <p className="text-2xl font-bold text-gray-900">
                {activeRoute.vehicles.length}
              </p>
              <p className="text-sm text-gray-500">Veículos</p>
            </div>
            <div className="text-center p-3 bg-gray-50 rounded-lg">
              <p className="text-2xl font-bold text-gray-900">
                {activeRoute.total_distance_km.toFixed(1)} km
              </p>
              <p className="text-sm text-gray-500">Distância Total</p>
            </div>
            <div className="text-center p-3 bg-gray-50 rounded-lg">
              <p className="text-2xl font-bold text-gray-900">
                R$ {activeRoute.vehicles.reduce((sum: number, v: any) => sum + v.estimated_cost, 0).toFixed(2)}
              </p>
              <p className="text-sm text-gray-500">Custo Estimado</p>
            </div>
          </div>

          {/* Vehicle Routes */}
          <div className="space-y-4">
            {activeRoute.vehicles.map((vehicleRoute: any) => (
              <div
                key={vehicleRoute.vehicle_id}
                className="border rounded-lg overflow-hidden"
              >
                <div className="bg-gray-50 px-4 py-3 flex items-center justify-between">
                  <div>
                    <h4 className="font-medium text-gray-900">
                      {vehicleRoute.vehicle_name}
                    </h4>
                    <p className="text-sm text-gray-500">
                      {vehicleRoute.vehicle_plate} • {vehicleRoute.vehicle_type}
                    </p>
                  </div>
                  <div className="text-right text-sm">
                    <p className="font-medium">
                      {vehicleRoute.total_distance_km.toFixed(1)} km
                    </p>
                    <p className="text-gray-500">
                      R$ {vehicleRoute.estimated_cost.toFixed(2)}
                    </p>
                  </div>
                </div>

                <div className="divide-y">
                  {vehicleRoute.stops.map((stop: any) => (
                    <div
                      key={stop.id}
                      className="px-4 py-3 flex items-center gap-4"
                    >
                      <div className="flex-shrink-0 w-8 h-8 rounded-full bg-primary-100 text-primary-700 flex items-center justify-center font-medium text-sm">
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
                      <div className="text-right text-sm flex-shrink-0">
                        <div className="flex items-center gap-1 text-gray-600">
                          <Clock className="w-3 h-3" />
                          {new Date(stop.planned_arrival).toLocaleTimeString('pt-BR', {
                            hour: '2-digit',
                            minute: '2-digit',
                          })}
                        </div>
                        <span
                          className={`badge text-xs ${
                            stop.status === 'DELIVERED'
                              ? 'badge-delivered'
                              : stop.status === 'IN_PROGRESS'
                              ? 'badge-in_progress'
                              : stop.status === 'FAILED'
                              ? 'badge-failed'
                              : 'badge-pending'
                          }`}
                        >
                          {stop.status}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* History */}
      {routesHistory && routesHistory.items.length > 0 && (
        <div className="card">
          <h3 className="text-lg font-semibold mb-4">Histórico de Planos</h3>
          <div className="space-y-2">
            {routesHistory.items.slice(0, 5).map((plan: any) => (
              <div
                key={plan.id}
                className="flex items-center justify-between p-3 bg-gray-50 rounded-lg"
              >
                <div>
                  <p className="font-medium text-sm">
                    {new Date(plan.created_at).toLocaleString('pt-BR')}
                  </p>
                  <p className="text-xs text-gray-500">
                    {plan.algo_used} • {plan.total_distance_km.toFixed(1)} km
                  </p>
                </div>
                <span
                  className={`badge text-xs ${
                    plan.status === 'ACTIVE'
                      ? 'badge-in_progress'
                      : plan.status === 'COMPLETED'
                      ? 'badge-delivered'
                      : 'badge-pending'
                  }`}
                >
                  {plan.status}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
