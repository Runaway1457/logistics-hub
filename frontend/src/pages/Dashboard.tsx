import { useQuery, useMutation } from 'react-query'
import { useState } from 'react'
import {
  Package,
  Truck,
  Route,
  TrendingUp,
  Clock,
  AlertCircle,
  CheckCircle,
  XCircle,
  Play,
  RefreshCw,
} from 'lucide-react'
import { kpisApi, ordersApi, vehiclesApi, routesApi } from '../services/api'

export default function Dashboard() {
  const [isOptimizing, setIsOptimizing] = useState(false)

  const { data: dashboard, isLoading: loadingDashboard, refetch } = useQuery(
    'dashboard',
    () => kpisApi.getDashboard().then((r) => r.data)
  )

  const { data: ordersData } = useQuery('orders-pending', () =>
    ordersApi.list({ status: 'PENDING', limit: 10 }).then((r) => r.data)
  )

  const { data: vehiclesData } = useQuery('vehicles-available', () =>
    vehiclesApi.list({ status: 'AVAILABLE' }).then((r) => r.data)
  )

  const optimizeMutation = useMutation(
    () => routesApi.optimize({ algo: 'heuristic' }),
    {
      onSuccess: () => {
        setIsOptimizing(false)
        refetch()
      },
      onError: () => {
        setIsOptimizing(false)
      },
    }
  )

  const activateMutation = useMutation(
    (routePlanId: string) => routesApi.activate(routePlanId),
    {
      onSuccess: () => refetch(),
    }
  )

  const handleOptimize = () => {
    setIsOptimizing(true)
    optimizeMutation.mutate()
  }

  const stats = [
    {
      name: 'Pedidos Pendentes',
      value: dashboard?.pending_orders || 0,
      icon: Package,
      color: 'bg-yellow-500',
    },
    {
      name: 'Em Rota',
      value: dashboard?.in_progress_orders || 0,
      icon: Route,
      color: 'bg-blue-500',
    },
    {
      name: 'Entregues Hoje',
      value: dashboard?.today_deliveries || 0,
      icon: CheckCircle,
      color: 'bg-green-500',
    },
    {
      name: 'Falhas',
      value: dashboard?.failed_orders || 0,
      icon: XCircle,
      color: 'bg-red-500',
    },
  ]

  const vehicleStats = [
    {
      name: 'Disponíveis',
      value: dashboard?.vehicles_available || 0,
      color: 'text-green-600',
    },
    {
      name: 'Em Rota',
      value: dashboard?.vehicles_on_route || 0,
      color: 'text-blue-600',
    },
    {
      name: 'Manutenção',
      value: dashboard?.vehicles_maintenance || 0,
      color: 'text-orange-600',
    },
  ]

  if (loadingDashboard) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600"></div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Stats Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {stats.map((stat) => (
          <div key={stat.name} className="card">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm text-gray-500">{stat.name}</p>
                <p className="text-2xl font-bold text-gray-900">{stat.value}</p>
              </div>
              <div className={`p-3 rounded-lg ${stat.color}`}>
                <stat.icon className="w-6 h-6 text-white" />
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Actions */}
      <div className="card">
        <h3 className="text-lg font-semibold mb-4">Ações Rápidas</h3>
        <div className="flex flex-wrap gap-3">
          {!dashboard?.active_route_plan_id ? (
            <button
              onClick={handleOptimize}
              disabled={isOptimizing || (ordersData?.total || 0) === 0}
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
            <span className="text-sm text-gray-500 flex items-center gap-2">
              <CheckCircle className="w-4 h-4 text-green-500" />
              Plano ativo: {dashboard.active_route_plan_id}
            </span>
          )}

          {dashboard?.active_route_plan_id && dashboard.active_route_plan_status === 'PLANNED' && (
            <button
              onClick={() => activateMutation.mutate(dashboard.active_route_plan_id!)}
              className="btn btn-success flex items-center gap-2"
            >
              <Play className="w-4 h-4" />
              Ativar Plano
            </button>
          )}
        </div>
      </div>

      {/* Two columns */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Vehicle Status */}
        <div className="card">
          <h3 className="text-lg font-semibold mb-4 flex items-center gap-2">
            <Truck className="w-5 h-5" />
            Status da Frota
          </h3>
          <div className="space-y-3">
            {vehicleStats.map((stat) => (
              <div key={stat.name} className="flex items-center justify-between">
                <span className="text-gray-600">{stat.name}</span>
                <span className={`font-semibold ${stat.color}`}>{stat.value}</span>
              </div>
            ))}
          </div>

          {vehiclesData && vehiclesData.items.length > 0 && (
            <div className="mt-4 pt-4 border-t">
              <p className="text-sm text-gray-500 mb-2">Veículos Disponíveis:</p>
              <div className="flex flex-wrap gap-2">
                {vehiclesData.items.slice(0, 5).map((v: any) => (
                  <span
                    key={v.id}
                    className="px-2 py-1 bg-gray-100 rounded text-xs font-medium"
                  >
                    {v.plate}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Today's Performance */}
        <div className="card">
          <h3 className="text-lg font-semibold mb-4 flex items-center gap-2">
            <TrendingUp className="w-5 h-5" />
            Desempenho Hoje
          </h3>
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-gray-600">Taxa de Pontualidade</span>
              <span className="text-xl font-bold text-green-600">
                {dashboard?.today_on_time_rate || 0}%
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-gray-600">KM Executados</span>
              <span className="text-xl font-bold text-blue-600">
                {dashboard?.today_km_executed?.toFixed(1) || 0} km
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-gray-600">Custo Estimado</span>
              <span className="text-xl font-bold text-purple-600">
                R$ {dashboard?.today_estimated_cost?.toFixed(2) || 0}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Pending Orders */}
      {ordersData && ordersData.items.length > 0 && (
        <div className="card">
          <h3 className="text-lg font-semibold mb-4 flex items-center gap-2">
            <Clock className="w-5 h-5" />
            Pedidos Pendentes ({ordersData.total})
          </h3>
          <div className="overflow-x-auto">
            <table className="table">
              <thead>
                <tr>
                  <th>Cliente</th>
                  <th>Endereço</th>
                  <th>Prioridade</th>
                  <th>Janela</th>
                </tr>
              </thead>
              <tbody>
                {ordersData.items.slice(0, 5).map((order: any) => (
                  <tr key={order.id}>
                    <td className="font-medium">{order.customer_name}</td>
                    <td className="text-gray-500 truncate max-w-xs">
                      {order.address_text}
                    </td>
                    <td>
                      <span
                        className={`badge ${
                          order.priority >= 8
                            ? 'bg-red-100 text-red-800'
                            : order.priority >= 5
                            ? 'bg-yellow-100 text-yellow-800'
                            : 'bg-gray-100 text-gray-800'
                        }`}
                      >
                        {order.priority}
                      </span>
                    </td>
                    <td className="text-sm text-gray-500">
                      {new Date(order.time_window_start).toLocaleTimeString('pt-BR', {
                        hour: '2-digit',
                        minute: '2-digit',
                      })}
                      {' - '}
                      {new Date(order.time_window_end).toLocaleTimeString('pt-BR', {
                        hour: '2-digit',
                        minute: '2-digit',
                      })}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {(!ordersData || ordersData.items.length === 0) && (
        <div className="card text-center py-8">
          <AlertCircle className="w-12 h-12 text-gray-300 mx-auto mb-4" />
          <p className="text-gray-500">Nenhum pedido pendente</p>
          <p className="text-sm text-gray-400 mt-1">
            Importe pedidos via CSV ou crie manualmente
          </p>
        </div>
      )}
    </div>
  )
}
