import { useQuery, useMutation, useQueryClient } from 'react-query'
import { useState } from 'react'
import { Plus, Edit, Truck, Bike } from 'lucide-react'
import { vehiclesApi, Vehicle } from '../services/api'

export default function Vehicles() {
  const queryClient = useQueryClient()
  const [showForm, setShowForm] = useState(false)
  const [editingVehicle, setEditingVehicle] = useState<Vehicle | null>(null)

  const { data, isLoading } = useQuery('vehicles', () =>
    vehiclesApi.list().then((r) => r.data)
  )

  const mutation = useMutation(
    (data: any) =>
      editingVehicle
        ? vehiclesApi.update(editingVehicle.id, data)
        : vehiclesApi.create(data),
    {
      onSuccess: () => {
        queryClient.invalidateQueries('vehicles')
        setShowForm(false)
        setEditingVehicle(null)
      },
    }
  )

  const getStatusBadge = (status: string) => {
    const classes: Record<string, string> = {
      AVAILABLE: 'bg-green-100 text-green-800',
      ON_ROUTE: 'bg-blue-100 text-blue-800',
      MAINTENANCE: 'bg-orange-100 text-orange-800',
      OFFLINE: 'bg-gray-100 text-gray-800',
    }
    const labels: Record<string, string> = {
      AVAILABLE: 'Disponível',
      ON_ROUTE: 'Em Rota',
      MAINTENANCE: 'Manutenção',
      OFFLINE: 'Offline',
    }
    return (
      <span className={`badge ${classes[status]}`}>
        {labels[status]}
      </span>
    )
  }

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600"></div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex justify-between items-center">
        <h2 className="text-lg font-semibold text-gray-900">
          {data?.total || 0} veículos
        </h2>
        <button
          onClick={() => {
            setEditingVehicle(null)
            setShowForm(true)
          }}
          className="btn btn-primary flex items-center gap-2"
        >
          <Plus className="w-4 h-4" />
          Novo Veículo
        </button>
      </div>

      {/* Vehicle Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {data?.items.map((vehicle: Vehicle) => (
          <div key={vehicle.id} className="card">
            <div className="flex items-start justify-between mb-3">
              <div className="flex items-center gap-3">
                <div className={`p-2 rounded-lg ${
                  vehicle.type === 'MOTO' ? 'bg-blue-100' : 'bg-purple-100'
                }`}>
                  {vehicle.type === 'MOTO' ? (
                    <Bike className="w-5 h-5 text-blue-600" />
                  ) : (
                    <Truck className="w-5 h-5 text-purple-600" />
                  )}
                </div>
                <div>
                  <h3 className="font-semibold text-gray-900">{vehicle.name}</h3>
                  <p className="text-sm text-gray-500">{vehicle.plate}</p>
                </div>
              </div>
              {getStatusBadge(vehicle.status)}
            </div>

            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-500">Capacidade</span>
                <span className="font-medium">
                  {vehicle.capacity_weight} kg / {vehicle.capacity_volume} m³
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Custo/km</span>
                <span className="font-medium">R$ {vehicle.cost_per_km.toFixed(2)}</span>
              </div>
            </div>

            {vehicle.status === 'AVAILABLE' && (
              <div className="mt-4 pt-3 border-t">
                <button
                  onClick={() => {
                    setEditingVehicle(vehicle)
                    setShowForm(true)
                  }}
                  className="btn btn-secondary w-full flex items-center justify-center gap-2"
                >
                  <Edit className="w-4 h-4" />
                  Editar
                </button>
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Form Modal */}
      {showForm && (
        <VehicleFormModal
          vehicle={editingVehicle}
          onClose={() => {
            setShowForm(false)
            setEditingVehicle(null)
          }}
          onSubmit={(data) => mutation.mutate(data)}
          isLoading={mutation.isLoading}
        />
      )}
    </div>
  )
}

function VehicleFormModal({
  vehicle,
  onClose,
  onSubmit,
  isLoading,
}: {
  vehicle: Vehicle | null
  onClose: () => void
  onSubmit: (data: any) => void
  isLoading: boolean
}) {
  const [formData, setFormData] = useState({
    plate: vehicle?.plate || '',
    name: vehicle?.name || '',
    type: vehicle?.type || 'MOTO',
    capacity_weight: vehicle?.capacity_weight || 50,
    capacity_volume: vehicle?.capacity_volume || 0.5,
    cost_per_km: vehicle?.cost_per_km || 0.50,
  })

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    onSubmit(formData)
  }

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-lg max-w-md w-full">
        <div className="p-4 border-b">
          <h3 className="text-lg font-semibold">
            {vehicle ? 'Editar Veículo' : 'Novo Veículo'}
          </h3>
        </div>

        <form onSubmit={handleSubmit} className="p-4 space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Placa *
              </label>
              <input
                type="text"
                required
                value={formData.plate}
                onChange={(e) =>
                  setFormData({ ...formData, plate: e.target.value.toUpperCase() })
                }
                className="input"
                placeholder="ABC-1234"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Nome *
              </label>
              <input
                type="text"
                required
                value={formData.name}
                onChange={(e) =>
                  setFormData({ ...formData, name: e.target.value })
                }
                className="input"
                placeholder="Moto 01"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Tipo
            </label>
            <select
              value={formData.type}
              onChange={(e) =>
                setFormData({ ...formData, type: e.target.value as 'MOTO' | 'VAN' })
              }
              className="input"
            >
              <option value="MOTO">Moto</option>
              <option value="VAN">Van</option>
              <option value="TRUCK">Caminhão</option>
            </select>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Capacidade (kg)
              </label>
              <input
                type="number"
                value={formData.capacity_weight}
                onChange={(e) =>
                  setFormData({ ...formData, capacity_weight: parseFloat(e.target.value) })
                }
                className="input"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Volume (m³)
              </label>
              <input
                type="number"
                step="0.1"
                value={formData.capacity_volume}
                onChange={(e) =>
                  setFormData({ ...formData, capacity_volume: parseFloat(e.target.value) })
                }
                className="input"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Custo por km (R$)
            </label>
            <input
              type="number"
              step="0.01"
              value={formData.cost_per_km}
              onChange={(e) =>
                setFormData({ ...formData, cost_per_km: parseFloat(e.target.value) })
              }
              className="input"
            />
          </div>

          <div className="flex gap-3 pt-4">
            <button type="button" onClick={onClose} className="btn btn-secondary flex-1">
              Cancelar
            </button>
            <button
              type="submit"
              disabled={isLoading}
              className="btn btn-primary flex-1"
            >
              {isLoading ? 'Salvando...' : 'Salvar'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
