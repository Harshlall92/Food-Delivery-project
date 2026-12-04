import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { apiRequest, jsonRequest } from '../api/client.js'
import { useAuth } from '../auth/useAuth.js'

const blankRestaurant = { name: '', address: '', cuisine: '' }
const blankMenuItem = { name: '', description: '', price: '' }

function OwnerDashboardPage() {
  const { user, refreshUser } = useAuth()
  const [restaurant, setRestaurant] = useState(null)
  const [restaurantForm, setRestaurantForm] = useState(blankRestaurant)
  const [menuForm, setMenuForm] = useState(blankMenuItem)
  const [editingItemId, setEditingItemId] = useState('')
  const [editingItem, setEditingItem] = useState(blankMenuItem)
  const [needsRestaurant, setNeedsRestaurant] = useState(false)
  const [isLoading, setIsLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  async function loadRestaurant() {
    try {
      const data = await apiRequest('/api/restaurants/me')
      setRestaurant(data)
      setRestaurantForm({ name: data.name, address: data.address, cuisine: data.cuisine })
      setNeedsRestaurant(false)
    } catch (loadError) {
      if (loadError.status === 400) {
        setNeedsRestaurant(true)
        setRestaurant(null)
      } else {
        setError(loadError.message)
      }
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => {
    let active = true
    apiRequest('/api/restaurants/me')
      .then(data => {
        if (!active) return
        setRestaurant(data)
        setRestaurantForm({ name: data.name, address: data.address, cuisine: data.cuisine })
        setNeedsRestaurant(false)
      })
      .catch(loadError => {
        if (!active) return
        if (loadError.status === 400) {
          setNeedsRestaurant(true)
          setRestaurant(null)
        } else {
          setError(loadError.message)
        }
      })
      .finally(() => {
        if (active) setIsLoading(false)
      })
    return () => { active = false }
  }, [])

  async function saveRestaurant(event) {
    event.preventDefault()
    setError('')
    setNotice('')
    setSaving(true)
    try {
      const creatingRestaurant = needsRestaurant
      const path = creatingRestaurant ? '/api/restaurants' : '/api/restaurants/me'
      const result = await apiRequest(path, jsonRequest(creatingRestaurant ? 'POST' : 'PATCH', restaurantForm))
      if (creatingRestaurant) {
        await apiRequest(`/api/users/r/${user.id}`, jsonRequest('PATCH', { restaurant_id: result.id }))
        await refreshUser()
      }
      setRestaurant({ ...result, menu_items: restaurant?.menu_items || [] })
      setNeedsRestaurant(false)
      setNotice(creatingRestaurant ? 'Restaurant created.' : 'Restaurant details updated.')
    } catch (saveError) {
      setError(saveError.message)
    } finally {
      setSaving(false)
    }
  }

  async function addMenuItem(event) {
    event.preventDefault()
    setError('')
    setNotice('')
    setSaving(true)
    try {
      await apiRequest(`/api/restaurants/${restaurant.id}/menu`, jsonRequest('POST', {
        ...menuForm,
        price: Number(menuForm.price),
      }))
      setMenuForm(blankMenuItem)
      setIsLoading(true)
      await loadRestaurant()
      setNotice('Menu item added.')
    } catch (saveError) {
      setError(saveError.message)
    } finally {
      setSaving(false)
    }
  }

  function startMenuEdit(item) {
    setEditingItemId(item.id)
    setEditingItem({
      name: item.name,
      description: item.description || '',
      price: item.price,
      available: item.available !== false,
    })
  }

  async function saveMenuItem(event) {
    event.preventDefault()
    setError('')
    setNotice('')
    setSaving(true)
    try {
      await apiRequest(
        `/api/restaurants/${restaurant.id}/menu/${editingItemId}`,
        jsonRequest('PATCH', { ...editingItem, price: Number(editingItem.price) }),
      )
      setEditingItemId('')
      setIsLoading(true)
      await loadRestaurant()
      setNotice('Menu item updated.')
    } catch (saveError) {
      setError(saveError.message)
    } finally {
      setSaving(false)
    }
  }

  if (isLoading) return <p role="status">Loading restaurant dashboard…</p>

  return (
    <section className="page-stack">
      <header className="page-heading">
        <div>
          <p className="eyebrow">Restaurant owner</p>
          <h1>Dashboard</h1>
        </div>
        <Link to="/orders">Manage orders</Link>
      </header>
      {error && <p className="error-message" role="alert">{error}</p>}
      {notice && <p className="success-message" role="status">{notice}</p>}

      <section>
        <h2>{needsRestaurant ? 'Set up your restaurant' : 'Restaurant details'}</h2>
        <form className="form-card form-grid" onSubmit={saveRestaurant}>
          <label>Name<input value={restaurantForm.name} onChange={event => setRestaurantForm({ ...restaurantForm, name: event.target.value })} required /></label>
          <label>Address<input value={restaurantForm.address} onChange={event => setRestaurantForm({ ...restaurantForm, address: event.target.value })} required /></label>
          <label>Cuisine<input value={restaurantForm.cuisine} onChange={event => setRestaurantForm({ ...restaurantForm, cuisine: event.target.value })} required /></label>
          <button type="submit" disabled={saving}>{saving ? 'Saving…' : needsRestaurant ? 'Create restaurant' : 'Save restaurant'}</button>
        </form>
      </section>

      {restaurant && (
        <>
          <section className="page-stack">
            <h2>Menu items</h2>
            {restaurant.menu_items?.length ? (
              <ul className="card-list">
                {restaurant.menu_items.map(item => (
                  <li className="surface-card" key={item.id}>
                    {editingItemId === item.id ? (
                      <form className="form-grid" onSubmit={saveMenuItem}>
                        <label>Name<input value={editingItem.name} onChange={event => setEditingItem({ ...editingItem, name: event.target.value })} required /></label>
                        <label>Description<input value={editingItem.description} onChange={event => setEditingItem({ ...editingItem, description: event.target.value })} /></label>
                        <label>Price<input type="number" min="0.01" step="0.01" value={editingItem.price} onChange={event => setEditingItem({ ...editingItem, price: event.target.value })} required /></label>
                        <label className="checkbox-label"><input type="checkbox" checked={editingItem.available} onChange={event => setEditingItem({ ...editingItem, available: event.target.checked })} /> Available</label>
                        <div className="button-row">
                          <button type="submit" disabled={saving}>Save item</button>
                          <button className="secondary-button" type="button" onClick={() => setEditingItemId('')}>Cancel</button>
                        </div>
                      </form>
                    ) : (
                      <div className="menu-item">
                        <div>
                          <h3>{item.name}</h3>
                          <p>{item.description}</p>
                          <p>${Number(item.price).toFixed(2)} · {item.available === false ? 'Unavailable' : 'Available'}</p>
                        </div>
                        <button className="secondary-button" type="button" onClick={() => startMenuEdit(item)}>Edit</button>
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            ) : <p>No menu items yet.</p>}
          </section>
          <section>
            <h2>Add a menu item</h2>
            <form className="form-card form-grid" onSubmit={addMenuItem}>
              <label>Name<input value={menuForm.name} onChange={event => setMenuForm({ ...menuForm, name: event.target.value })} required /></label>
              <label>Description<input value={menuForm.description} onChange={event => setMenuForm({ ...menuForm, description: event.target.value })} /></label>
              <label>Price<input type="number" min="0.01" step="0.01" value={menuForm.price} onChange={event => setMenuForm({ ...menuForm, price: event.target.value })} required /></label>
              <button type="submit" disabled={saving}>{saving ? 'Saving…' : 'Add menu item'}</button>
            </form>
          </section>
        </>
      )}
    </section>
  )
}

export default OwnerDashboardPage
