import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { apiRequest } from '../api/client.js'

function OrderDetailPage() {
  const { orderId } = useParams()
  const [order, setOrder] = useState(null)
  const [error, setError] = useState('')
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    let active = true
    apiRequest(`/api/orders/${orderId}`)
      .then(data => {
        if (active) setOrder(data)
      })
      .catch(loadError => {
        if (active) setError(loadError.message)
      })
      .finally(() => {
        if (active) setIsLoading(false)
      })
    return () => { active = false }
  }, [orderId])

  if (isLoading) return <p role="status">Loading order…</p>
  if (error) return <p className="error-message" role="alert">{error}</p>
  if (!order) return null

  return (
    <section className="page-stack">
      <Link to="/orders">← Back to orders</Link>
      <header className="detail-heading">
        <p className="eyebrow">Order details</p>
        <h1>{order.restaurant_name}</h1>
        <p>Placed {new Date(order.order_date).toLocaleString()}</p>
      </header>
      <div className="surface-card page-stack">
        <p>Order ID: <code>{order.order_id}</code></p>
        <p>Customer: {order.customer_name}</p>
        {order.delivery_address && (
          <p>Deliver to: {order.delivery_address.address_line_1}, {order.delivery_address.city}, {order.delivery_address.province} {order.delivery_address.postal_code}</p>
        )}
        <p>Status: <strong>{order.status}</strong></p>
        <ul className="cart-list">
          {order.items.map((item, index) => (
            <li key={`${item.menu_item_name}-${index}`}>
              <span>{item.menu_item_name} × {item.quantity}</span>
              <span>${(Number(item.price_per_item) * item.quantity).toFixed(2)}</span>
            </li>
          ))}
        </ul>
        <p className="cart-total">Total <strong>${Number(order.total).toFixed(2)}</strong></p>
      </div>
    </section>
  )
}

export default OrderDetailPage