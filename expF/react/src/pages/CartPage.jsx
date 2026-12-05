import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { apiRequest, jsonRequest } from '../api/client.js'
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
  const [addressLabel, setAddressLabel] = useState(user.addresses?.[0]?.label || '')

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

  async function reloadCart() {
    try {
      setCart(await apiRequest(`/api/carts/${user.id}`))
    } catch (loadError) {
      if (loadError.status === 404) setCart(null) // removing the last item deletes the cart
      else throw loadError
    }
  }

  async function changeQuantity(item, quantity) {
    setError('')
    setNotice('')
    setSubmitting(true)
    try {
      if (quantity < 1) {
        await apiRequest(`/api/carts/me/items/${item.menu_item_id}`, { method: 'DELETE' })
      } else {
        await apiRequest(`/api/carts/me/items/${item.menu_item_id}`, jsonRequest('PATCH', { quantity }))
      }
      await reloadCart()
    } catch (changeError) {
      setError(changeError.message)
    } finally {
      setSubmitting(false)
    }
  }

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
      const query = addressLabel ? `?${new URLSearchParams({ address_label: addressLabel })}` : ''
      await apiRequest(`/api/orders${query}`, { method: 'POST' })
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
              {cart.items.map(item => (
                <li key={item.menu_item_id}>
                  <span>{item.menu_item_name}</span>
                  <span className="button-row">
                    <button type="button" className="secondary-button" aria-label={`Decrease ${item.menu_item_name}`}
                      onClick={() => changeQuantity(item, item.quantity - 1)} disabled={submitting}>−</button>
                    <span>{item.quantity}</span>
                    <button type="button" className="secondary-button" aria-label={`Increase ${item.menu_item_name}`}
                      onClick={() => changeQuantity(item, item.quantity + 1)} disabled={submitting}>+</button>
                    <button type="button" className="secondary-button"
                      onClick={() => changeQuantity(item, 0)} disabled={submitting}>Remove</button>
                  </span>
                  <span>${(Number(item.price) * item.quantity).toFixed(2)}</span>
                </li>
              ))}
            </ul>
          ) : <p>Your cart has no items.</p>}
          <p className="cart-total">Subtotal <strong>${Number(cart.sub_total).toFixed(2)}</strong></p>
          {hasAddress ? (
            <label>
              Deliver to
              <select value={addressLabel} onChange={event => setAddressLabel(event.target.value)}>
                {user.addresses.map(address => (
                  <option key={address.label} value={address.label}>
                    {address.label}: {address.address_line_1}, {address.city}
                  </option>
                ))}
              </select>
            </label>
          ) : (
            <p className="error-message" role="alert">
              Add a delivery address before placing an order. <Link to="/account">Go to My account</Link>
            </p>
          )}
          <div className="button-row">
            <button type="button" onClick={checkout} disabled={submitting || !cart.items.length || !hasAddress}>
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