import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { apiRequest, jsonRequest } from '../api/client.js'
import { useAuth } from '../auth/useAuth.js'

function RestaurantDetailPage() {
  const { restaurantId } = useParams()
  const { user } = useAuth()
  const navigate = useNavigate()
  const [restaurant, setRestaurant] = useState(null)
  const [isLoading, setIsLoading] = useState(true)
  const [addingItemId, setAddingItemId] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    apiRequest(`/api/restaurants/${restaurantId}`)
      .then(data => {
        if (active) setRestaurant(data)
      })
      .catch(loadError => {
        if (active) setError(loadError.message)
      })
      .finally(() => {
        if (active) setIsLoading(false)
      })
    return () => { active = false }
  }, [restaurantId])

  async function addToCart(item) {
    setError('')
    setAddingItemId(item.id)
    try {
      let hasCart = true
      try {
        await apiRequest(`/api/carts/${user.id}`)
      } catch (cartError) {
        if (cartError.status !== 404) throw cartError
        hasCart = false
      }

      const payload = { menu_item_id: item.id, quantity: 1 }
      await apiRequest(hasCart ? '/api/carts/me' : '/api/carts', jsonRequest('POST', payload))
      navigate('/cart')
    } catch (addError) {
      setError(addError.message)
    } finally {
      setAddingItemId('')
    }
  }

  if (isLoading) return <p role="status">Loading restaurant…</p>
  if (error && !restaurant) return <p className="error-message" role="alert">{error}</p>
  if (!restaurant) return null

  return (
    <section className="page-stack">
      <Link to="/restaurants">← All restaurants</Link>
      <header className="detail-heading">
        <p className="eyebrow">{restaurant.cuisine}</p>
        <h1>{restaurant.name}</h1>
        <p>{restaurant.address}</p>
      </header>
      <h2>Menu</h2>
      {error && <p className="error-message" role="alert">{error}</p>}
      {restaurant.menu_items?.length ? (
        <ul className="card-list">
          {restaurant.menu_items.map(item => (
            <li className="surface-card menu-item" key={item.id}>
              <div>
                <h3>{item.name}</h3>
                {item.description && <p>{item.description}</p>}
                <p className="price">${Number(item.price).toFixed(2)}</p>
                {item.available === false && <p className="muted">Currently unavailable</p>}
              </div>
              <button type="button" disabled={item.available === false || addingItemId === item.id} onClick={() => addToCart(item)}>
                {addingItemId === item.id ? 'Adding…' : 'Add to cart'}
              </button>
            </li>
          ))}
        </ul>
      ) : <p>This restaurant has no menu items yet.</p>}
    </section>
  )
}

export default RestaurantDetailPage
