import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { apiRequest } from '../api/client.js'
import { useAuth } from '../auth/useAuth.js'

function CartPage() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [cart, setCart] = useState(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const hasAddress = Boolean(user.addresses?.length)

  useEffect(() => {
    let active = true
    apiRequest(`/api/carts/${user.id}`)
      .then(data => {
        if (active) setCart(data)
      })
      .catch(loadError => {
        if (!active) return
        if (loadError.status === 404) setCart(null)
        else setError(loadError.message)
      })
      .finally(() => {
        if (active) setIsLoading(false)
      })
    return () => { active = false }
  }, [user.id])

  async function clearCart() {
    setError('')
    setSubmitting(true)
    try {
      await apiRequest(`/api/carts/${user.id}`, { method: 'DELETE' })
      setCart(null)
      setNotice('Cart cleared.')
    } catch (clearError) {
      setError(clearError.message)
    } finally {
      setSubmitting(false)
    }
  }

  async function checkout() {
    setError('')
    setSubmitting(true)
    try {
      await apiRequest('/api/orders', { method: 'POST' })
      navigate('/orders', { state: { notice: 'Order placed successfully.' } })
    } catch (checkoutError) {
      setError(checkoutError.message)
    } finally {
      setSubmitting(false)
    }
  }

  if (isLoading) return <p role="status">Loading your cart…</p>

  return (
    <section className="page-stack">
      <h1>Your cart</h1>
      {error && <p className="error-message" role="alert">{error}</p>}
      {notice && <p className="success-message" role="status">{notice}</p>}
      {!cart ? (
        <div className="surface-card">
          <p>Your cart is empty.</p>
          <Link className="button-link" to="/restaurants">Browse restaurants</Link>
        </div>
      ) : (
        <div className="surface-card page-stack">
          <h2>{cart.restaurant_name}</h2>
          {cart.items.length ? (
            <ul className="cart-list">
              {cart.items.map((item, index) => (
                <li key={`${item.menu_item_name}-${index}`}>
                  <span>{item.menu_item_name} <span className="muted">× {item.quantity}</span></span>
                  <span>${(Number(item.price) * item.quantity).toFixed(2)}</span>
                </li>
              ))}
            </ul>
          ) : <p>Your cart has no items.</p>}
          <p className="cart-total">Subtotal <strong>${Number(cart.sub_total).toFixed(2)}</strong></p>
          <p className="muted">Item quantities and individual removals are not supported by the current cart API.</p>
          {!hasAddress && (
            <p className="error-message" role="alert">
              Add a delivery address before placing an order. <Link to="/account">Go to My account</Link>
            </p>
          )}
          <div className="button-row">
            <button type="button" onClick={checkout} disabled={submitting || !cart.items.length}>
              {submitting ? 'Processing…' : 'Place order'}
            </button>
            <button type="button" className="secondary-button" onClick={clearCart} disabled={submitting}>
              Clear cart
            </button>
          </div>
        </div>
      )}
    </section>
  )
}

export default CartPage
