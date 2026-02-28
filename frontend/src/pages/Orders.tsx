import { useQuery, useMutation, useQueryClient } from 'react-query'
import { useState, useRef } from 'react'
import { Plus, Upload, Trash2, Edit, X } from 'lucide-react'
import { ordersApi, Order } from '../services/api'

export default function Orders() {
  const queryClient = useQueryClient()
  const fileInputRef = useRef<HTMLInputElement>(null)
  const [statusFilter, setStatusFilter] = useState<string>('')
  const [showForm, setShowForm] = useState(false)
  const [editingOrder, setEditingOrder] = useState<Order | null>(null)

  const { data, isLoading } = useQuery('orders', () =>
    ordersApi.list({ status: statusFilter || undefined, limit: 100 }).then((r) => r.data)
  )

  const deleteMutation = useMutation((id: string) => ordersApi.delete(id), {
    onSuccess: () => {
      queryClient.invalidateQueries('orders')
    },
  })

  const uploadMutation = useMutation(
    (file: File) => ordersApi.uploadCsv(file),
    {
      onSuccess: () => {
        queryClient.invalidateQueries('orders')
        if (fileInputRef.current) {
          fileInputRef.current.value = ''
        }
      },
    }
  )

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (file) {
      uploadMutation.mutate(file)
    }
  }

  const getStatusBadge = (status: string) => {
    const classes: Record<string, string> = {
      PENDING: 'badge-pending',
      ASSIGNED: 'badge-assigned',
      IN_PROGRESS: 'badge-in_progress',
      DELIVERED: 'badge-delivered',
      FAILED: 'badge-failed',
    }
    const labels: Record<string, string> = {
      PENDING: 'Pendente',
      ASSIGNED: 'Atribuído',
      IN_PROGRESS: 'Em Progresso',
      DELIVERED: 'Entregue',
      FAILED: 'Falhou',
    }
    return (
      <span className={`badge ${classes[status] || 'bg-gray-100 text-gray-800'}`}>
        {labels[status] || status}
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
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="flex items-center gap-3">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="input w-auto"
          >
            <option value="">Todos os Status</option>
            <option value="PENDING">Pendente</option>
            <option value="ASSIGNED">Atribuído</option>
            <option value="IN_PROGRESS">Em Progresso</option>
            <option value="DELIVERED">Entregue</option>
            <option value="FAILED">Falhou</option>
          </select>
        </div>

        <div className="flex gap-2">
          <input
            type="file"
            ref={fileInputRef}
            accept=".csv"
            onChange={handleFileUpload}
            className="hidden"
          />
          <button
            onClick={() => fileInputRef.current?.click()}
            disabled={uploadMutation.isLoading}
            className="btn btn-secondary flex items-center gap-2"
          >
            <Upload className="w-4 h-4" />
            Importar CSV
          </button>
          <button
            onClick={() => setShowForm(true)}
            className="btn btn-primary flex items-center gap-2"
          >
            <Plus className="w-4 h-4" />
            Novo Pedido
          </button>
        </div>
      </div>

      {uploadMutation.isLoading && (
        <div className="bg-blue-50 text-blue-600 p-3 rounded-lg">
          Importando arquivo CSV...
        </div>
      )}

      {uploadMutation.isError && (
        <div className="bg-red-50 text-red-600 p-3 rounded-lg">
          Erro ao importar CSV
        </div>
      )}

      {/* Orders Table */}
      {data && data.items.length > 0 ? (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="table">
              <thead>
                <tr>
                  <th>Cliente</th>
                  <th>Endereço</th>
                  <th>Peso</th>
                  <th>Prioridade</th>
                  <th>Janela</th>
                  <th>Status</th>
                  <th className="text-right">Ações</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((order: Order) => (
                  <tr key={order.id}>
                    <td>
                      <div>
                        <p className="font-medium">{order.customer_name}</p>
                        <p className="text-sm text-gray-500">{order.customer_phone}</p>
                      </div>
                    </td>
                    <td className="max-w-xs truncate">{order.address_text}</td>
                    <td>{order.weight} kg</td>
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
                    <td className="text-sm">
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
                    <td>{getStatusBadge(order.status)}</td>
                    <td className="text-right">
                      <div className="flex justify-end gap-2">
                        {order.status === 'PENDING' && (
                          <>
                            <button
                              onClick={() => {
                                setEditingOrder(order)
                                setShowForm(true)
                              }}
                              className="p-2 text-gray-400 hover:text-primary-600 rounded-lg hover:bg-gray-100"
                            >
                              <Edit className="w-4 h-4" />
                            </button>
                            <button
                              onClick={() => {
                                if (confirm('Deseja excluir este pedido?')) {
                                  deleteMutation.mutate(order.id)
                                }
                              }}
                              className="p-2 text-gray-400 hover:text-red-600 rounded-lg hover:bg-gray-100"
                            >
                              <Trash2 className="w-4 h-4" />
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="card text-center py-12">
          <p className="text-gray-500">Nenhum pedido encontrado</p>
        </div>
      )}

      {/* Order Form Modal */}
      {showForm && (
        <OrderFormModal
          order={editingOrder}
          onClose={() => {
            setShowForm(false)
            setEditingOrder(null)
          }}
          onSuccess={() => {
            setShowForm(false)
            setEditingOrder(null)
            queryClient.invalidateQueries('orders')
          }}
        />
      )}
    </div>
  )
}

function OrderFormModal({
  order,
  onClose,
  onSuccess,
}: {
  order: Order | null
  onClose: () => void
  onSuccess: () => void
}) {
  const [formData, setFormData] = useState({
    customer_name: order?.customer_name || '',
    customer_phone: order?.customer_phone || '',
    address_text: order?.address_text || '',
    lat: order?.lat || -23.5505,
    lon: order?.lon || -46.6333,
    weight: order?.weight || 1,
    volume: order?.volume || 0.01,
    priority: order?.priority || 5,
    time_window_start: order?.time_window_start
      ? order.time_window_start.slice(0, 16)
      : new Date().toISOString().slice(0, 16),
    time_window_end: order?.time_window_end
      ? order.time_window_end.slice(0, 16)
      : new Date(Date.now() + 4 * 60 * 60 * 1000).toISOString().slice(0, 16),
    notes: order?.notes || '',
  })

  const mutation = useMutation(
    (data: any) =>
      order
        ? ordersApi.update(order.id, data)
        : ordersApi.create(data),
    {
      onSuccess: () => {
        onSuccess()
      },
    }
  )

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    mutation.mutate({
      ...formData,
      time_window_start: new Date(formData.time_window_start).toISOString(),
      time_window_end: new Date(formData.time_window_end).toISOString(),
    })
  }

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-lg max-w-lg w-full max-h-[90vh] overflow-y-auto">
        <div className="p-4 border-b flex items-center justify-between">
          <h3 className="text-lg font-semibold">
            {order ? 'Editar Pedido' : 'Novo Pedido'}
          </h3>
          <button onClick={onClose} className="p-2 hover:bg-gray-100 rounded-lg">
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-4 space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Nome do Cliente *
            </label>
            <input
              type="text"
              required
              value={formData.customer_name}
              onChange={(e) =>
                setFormData({ ...formData, customer_name: e.target.value })
              }
              className="input"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Telefone
            </label>
            <input
              type="text"
              value={formData.customer_phone}
              onChange={(e) =>
                setFormData({ ...formData, customer_phone: e.target.value })
              }
              className="input"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Endereço *
            </label>
            <input
              type="text"
              required
              value={formData.address_text}
              onChange={(e) =>
                setFormData({ ...formData, address_text: e.target.value })
              }
              className="input"
            />
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Latitude *
              </label>
              <input
                type="number"
                step="0.000001"
                required
                value={formData.lat}
                onChange={(e) =>
                  setFormData({ ...formData, lat: parseFloat(e.target.value) })
                }
                className="input"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Longitude *
              </label>
              <input
                type="number"
                step="0.000001"
                required
                value={formData.lon}
                onChange={(e) =>
                  setFormData({ ...formData, lon: parseFloat(e.target.value) })
                }
                className="input"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Peso (kg)
              </label>
              <input
                type="number"
                step="0.1"
                value={formData.weight}
                onChange={(e) =>
                  setFormData({ ...formData, weight: parseFloat(e.target.value) })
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
                step="0.001"
                value={formData.volume}
                onChange={(e) =>
                  setFormData({ ...formData, volume: parseFloat(e.target.value) })
                }
                className="input"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Prioridade (1-10)
            </label>
            <input
              type="number"
              min="1"
              max="10"
              value={formData.priority}
              onChange={(e) =>
                setFormData({ ...formData, priority: parseInt(e.target.value) })
              }
              className="input"
            />
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Início da Janela
              </label>
              <input
                type="datetime-local"
                value={formData.time_window_start}
                onChange={(e) =>
                  setFormData({ ...formData, time_window_start: e.target.value })
                }
                className="input"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Fim da Janela
              </label>
              <input
                type="datetime-local"
                value={formData.time_window_end}
                onChange={(e) =>
                  setFormData({ ...formData, time_window_end: e.target.value })
                }
                className="input"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Observações
            </label>
            <textarea
              value={formData.notes}
              onChange={(e) =>
                setFormData({ ...formData, notes: e.target.value })
              }
              className="input"
              rows={2}
            />
          </div>

          {mutation.isError && (
            <div className="bg-red-50 text-red-600 p-3 rounded-lg text-sm">
              Erro ao salvar pedido
            </div>
          )}

          <div className="flex gap-3 pt-4">
            <button type="button" onClick={onClose} className="btn btn-secondary flex-1">
              Cancelar
            </button>
            <button
              type="submit"
              disabled={mutation.isLoading}
              className="btn btn-primary flex-1"
            >
              {mutation.isLoading ? 'Salvando...' : 'Salvar'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
