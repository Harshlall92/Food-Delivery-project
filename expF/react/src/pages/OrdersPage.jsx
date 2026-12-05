import { useCallback, useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router'
import { apiRequest, jsonRequest } from '../api/client.js'
import { useAuth } from '../auth/useAuth.js'

const orderStatuses = ['pending', 'confirmed', 'preparing', 'ready', 'picked up', 'delivered', 'cancelled']

function OrdersPage() {
  const { user } = useAuth()
  const location = useLocation()
  const [orders, setOrders] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState(location.state?.notice || '')
  const [updatingId, setUpdatingId] = useState('')

  const fetchOrders = useCallback(async () => {
    let path = '/api/orders'
    if (user.role === 'restaurant_owner') {
      const restaurant = await apiRequest('/api/restaurants/me')
      path += `?${new URLSearchParams({ restaurant_id: restaurant.id })}`
    }
    return apiRequest(path)
  }, [user.role])

  useEffect(() => {
    let active = true
    fetchOrders()
      .then(data => {
        if (active) setOrders(data)
      })
      .catch(loadError => {
        if (active) {
          setError(loadError.message)
          setOrders([])
        }
      })
      .finally(() => {
        if (active) setIsLoading(false)
      })
    return () => { active = false }
  }, [fetchOrders])

  async function updateStatus(order, status) {
    setError('')
    setNotice('')
    setIsLoading(true)
    setUpdatingId(order.order_id)
    try {
      await apiRequest(`/api/orders/${order.order_id}/status`, jsonRequest('PATCH', { status }))
      setOrders(await fetchOrders())
      setNotice('Order status updated.')
    } catch (updateError) {
      setError(updateError.message)
    } finally {
      setUpdatingId('')
      setIsLoading(false)
    }
  }

  const canUpdateStatus = user.role === 'restaurant_owner' || user.role === 'admin'

  return (
    <section className="page-stack">
      <header className="page-heading">
        <div>
          <p className="eyebrow">{user.role === 'customer' ? 'Your purchases' : 'Order management'}</p>
          <h1>Orders</h1>
        </div>
      </header>
      {notice && <p className="success-message" role="status">{notice}</p>}
      {error && <p className="error-message" role="alert">{error}</p>}
      {isLoading ? <p role="status">Loading orders…</p> : orders.length ? (
        <ul className="card-list">
          {orders.map(order => (
            <li className="surface-card order-card" key={order.order_id}>
              <div className="order-heading">
                <div>
                  <h2>Order {order.order_id.slice(0, 8)}</h2>
                  <p>{order.restaurant_name} · {new Date(order.order_date).toLocaleString()}</p>
                  {user.role !== 'customer' && <p>Customer: {order.customer_name}</p>}
                </div>
                <strong>${Number(order.total).toFixed(2)}</strong>
              </div>
              <p>Status: <strong>{order.status}</strong></p>
              <div className="button-row">
                <Link to={`/orders/${order.order_id}`}>View details</Link>
                {canUpdateStatus && (
                  <label>
                    Update status
                    <select
                      value={order.status}
                      disabled={updatingId === order.order_id}
                      onChange={event => updateStatus(order, event.target.value)}
                    >
                      {orderStatuses.map(status => <option key={status}>{status}</option>)}
                    </select>
                  </label>
                )}
              </div>
            </li>
          ))}
        </ul>
      ) : !error ? (
        <div className="surface-card">
          <p>No orders to show.</p>
          {user.role === 'customer' && <Link to="/restaurants">Browse restaurants</Link>}
        </div>
      ) : null}
    </section>
  )
}

export default OrdersPage
