import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { apiRequest, jsonRequest } from '../api/client.js'

function AdminDashboardPage() {
  const [restaurants, setRestaurants] = useState([])
  const [orders, setOrders] = useState([])
  const [selectedRestaurant, setSelectedRestaurant] = useState(null)
  const [restaurantForm, setRestaurantForm] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [isLoading, setIsLoading] = useState(true)
  const [saving, setSaving] = useState(false)

  async function loadDashboard() {
    try {
      const [restaurantData, orderData] = await Promise.all([
        apiRequest('/api/restaurants'),
        apiRequest('/api/orders'),
      ])
      setRestaurants(restaurantData)
      setOrders(orderData)
    } catch (loadError) {
      setError(loadError.message)
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => {
    let active = true
    Promise.all([
      apiRequest('/api/restaurants'),
      apiRequest('/api/orders'),
    ])
      .then(([restaurantData, orderData]) => {
        if (!active) return
        setRestaurants(restaurantData)
        setOrders(orderData)
      })
      .catch(loadError => {
        if (active) setError(loadError.message)
      })
      .finally(() => {
        if (active) setIsLoading(false)
      })
    return () => { active = false }
  }, [])

  function beginEdit(restaurant) {
    setSelectedRestaurant(restaurant)
    setRestaurantForm({
      name: restaurant.name,
      address: restaurant.address,
      cuisine: restaurant.cuisine,
      active: restaurant.active,
    })
  }

  async function saveRestaurant(event) {
    event.preventDefault()
    setError('')
    setNotice('')
    setSaving(true)
    try {
      await apiRequest(`/api/restaurants/${selectedRestaurant.id}`, jsonRequest('PATCH', restaurantForm))
      setSelectedRestaurant(null)
      setRestaurantForm(null)
      setIsLoading(true)
      await loadDashboard()
      setNotice('Restaurant updated.')
    } catch (saveError) {
      setError(saveError.message)
    } finally {
      setSaving(false)
    }
  }

  if (isLoading) return <p role="status">Loading admin dashboard…</p>

  return (
    <section className="page-stack">
      <h1>Admin dashboard</h1>
      {error && <p className="error-message" role="alert">{error}</p>}
      {notice && <p className="success-message" role="status">{notice}</p>}

      <section className="page-stack">
        <h2>Restaurants</h2>
        {restaurants.length ? (
          <ul className="card-list">
            {restaurants.map(restaurant => (
              <li className="surface-card" key={restaurant.id}>
                {selectedRestaurant?.id === restaurant.id ? (
                  <form className="form-grid" onSubmit={saveRestaurant}>
                    <label>Name<input value={restaurantForm.name} onChange={event => setRestaurantForm({ ...restaurantForm, name: event.target.value })} required /></label>
                    <label>Address<input value={restaurantForm.address} onChange={event => setRestaurantForm({ ...restaurantForm, address: event.target.value })} required /></label>
                    <label>Cuisine<input value={restaurantForm.cuisine} onChange={event => setRestaurantForm({ ...restaurantForm, cuisine: event.target.value })} required /></label>
                    <label className="checkbox-label"><input type="checkbox" checked={restaurantForm.active} onChange={event => setRestaurantForm({ ...restaurantForm, active: event.target.checked })} /> Active</label>
                    <div className="button-row">
                      <button type="submit" disabled={saving}>Save</button>
                      <button type="button" className="secondary-button" onClick={() => setSelectedRestaurant(null)}>Cancel</button>
                    </div>
                  </form>
                ) : (
                  <div className="menu-item">
                    <div>
                      <h3>{restaurant.name}</h3>
                      <p>{restaurant.cuisine} · {restaurant.address}</p>
                      <p>{restaurant.active ? 'Active' : 'Inactive'}</p>
                    </div>
                    <button className="secondary-button" type="button" onClick={() => beginEdit(restaurant)}>Edit</button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        ) : <p>No restaurants found.</p>}
      </section>

      <section className="page-stack">
        <header className="page-heading">
          <h2>Orders</h2>
          <Link to="/orders">Open order management</Link>
        </header>
        {orders.length ? (
          <ul className="card-list">
            {orders.slice(0, 10).map(order => (
              <li className="surface-card order-heading" key={order.order_id}>
                <div>
                  <h3>{order.restaurant_name}</h3>
                  <p>{order.customer_name} · {order.status}</p>
                </div>
                <Link to={`/orders/${order.order_id}`}>Details</Link>
              </li>
            ))}
          </ul>
        ) : <p>No orders found.</p>}
      </section>
    </section>
  )
}

export default AdminDashboardPage
