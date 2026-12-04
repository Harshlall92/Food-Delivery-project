import { useEffect, useState } from 'react'
import { apiRequest } from '../api/client.js'
import { useAuth } from '../auth/useAuth.js'

const orderStatuses = ['pending', 'confirmed', 'preparing', 'ready', 'picked up', 'delivered', 'cancelled']
const limitOptions = [5, 10, 20]

function money(value) {
  return `$${Number(value).toFixed(2)}`
}

async function fetchReports(user, limit) {
  const isOwner = user.role === 'restaurant_owner'

  // The report endpoints cover every restaurant. An owner only sees their own restaurant here,
  // so ask for a long ranking and trim it down to their menu afterwards.
  const [revenue, topItems] = await Promise.all([
    apiRequest('/api/reports/revenue-by-restaurant'),
    apiRequest(`/api/reports/top-menu-items?limit=${isOwner ? 1000 : limit}`),
  ])

  let restaurants
  let counts
  if (isOwner) {
    const mine = await apiRequest('/api/restaurants/me')
    const orders = await apiRequest(`/api/orders?${new URLSearchParams({ restaurant_id: mine.id })}`)
    restaurants = [mine]
    counts = Object.fromEntries(orderStatuses.map(status => [status, 0]))
    orders.forEach(order => { counts[order.status] = (counts[order.status] || 0) + 1 })
  } else {
    counts = await apiRequest('/api/reports/order-status-counts')
    const list = await apiRequest('/api/restaurants')
    // The reports only return ids, so load each restaurant's menu to show names instead.
    restaurants = await Promise.all(list.map(restaurant => apiRequest(`/api/restaurants/${restaurant.id}`).catch(() => restaurant)))
  }

  const restaurantNames = {}
  const menuItems = {}
  restaurants.forEach(restaurant => {
    restaurantNames[restaurant.id] = restaurant.name
    ;(restaurant.menu_items || []).forEach(item => {
      menuItems[item.id] = { name: item.name, restaurantName: restaurant.name }
    })
  })

  const revenueRows = Object.entries(revenue)
    .filter(([restaurantId]) => !isOwner || restaurantNames[restaurantId])
    .map(([restaurantId, amount]) => ({
      id: restaurantId,
      name: restaurantNames[restaurantId] || `Restaurant ${restaurantId.slice(0, 8)}`,
      amount: Number(amount),
    }))
    .sort((a, b) => b.amount - a.amount)

  const topRows = topItems
    .filter(item => !isOwner || menuItems[item.menu_item_id])
    .slice(0, limit)
    .map(item => ({
      id: item.menu_item_id,
      name: menuItems[item.menu_item_id]?.name || `Menu item ${item.menu_item_id.slice(0, 8)}`,
      restaurantName: menuItems[item.menu_item_id]?.restaurantName || '',
      quantity: item.quantity,
    }))

  return { counts, revenueRows, topRows }
}

function ReportsPage() {
  const { user } = useAuth()
  const [limit, setLimit] = useState(5)
  const [result, setResult] = useState(null)

  useEffect(() => {
    let active = true
    fetchReports(user, limit)
      .then(data => {
        if (active) setResult({ limit, data })
      })
      .catch(loadError => {
        if (active) setResult({ limit, error: loadError.message })
      })
    return () => { active = false }
  }, [user, limit])

  const isLoading = result?.limit !== limit
  const isOwner = user.role === 'restaurant_owner'

  if (!result) return <p role="status">Loading reports…</p>

  const { data, error } = result
  const counts = data?.counts || {}
  const totalOrders = Object.values(counts).reduce((sum, count) => sum + count, 0)
  const totalRevenue = (data?.revenueRows || []).reduce((sum, row) => sum + row.amount, 0)
  const maxCount = Math.max(1, ...Object.values(counts))
  const maxRevenue = Math.max(1, ...(data?.revenueRows || []).map(row => row.amount))
  const maxQuantity = Math.max(1, ...(data?.topRows || []).map(row => row.quantity))

  return (
    <section className="page-stack">
      <header className="page-heading">
        <div>
          <p className="eyebrow">{isOwner ? 'Your restaurant' : 'All restaurants'}</p>
          <h1>Reports</h1>
        </div>
      </header>
      {error && <p className="error-message" role="alert">{error}</p>}
      {isLoading && <p role="status">Loading reports…</p>}

      {data && (
        <>
          <div className="stat-grid">
            <div className="surface-card stat-card"><span className="muted">Total orders</span><strong>{totalOrders}</strong></div>
            <div className="surface-card stat-card"><span className="muted">Delivered</span><strong>{counts.delivered || 0}</strong></div>
            <div className="surface-card stat-card"><span className="muted">Cancelled</span><strong>{counts.cancelled || 0}</strong></div>
            <div className="surface-card stat-card"><span className="muted">Revenue</span><strong>{money(totalRevenue)}</strong></div>
          </div>

          <section className="surface-card page-stack">
            <h2>Orders by status</h2>
            <ul className="bar-list">
              {orderStatuses.map(status => (
                <li key={status}>
                  <span className="bar-label">{status}</span>
                  <span className="bar-track"><span className="bar-fill" style={{ width: `${((counts[status] || 0) / maxCount) * 100}%` }} /></span>
                  <strong className="bar-value">{counts[status] || 0}</strong>
                </li>
              ))}
            </ul>
          </section>

          <section className="surface-card page-stack">
            <div>
              <h2>Revenue by restaurant</h2>
              <p className="muted">Delivered orders only. Cancelled and unfinished orders are not counted.</p>
            </div>
            {data.revenueRows.length ? (
              <ul className="bar-list">
                {data.revenueRows.map(row => (
                  <li key={row.id}>
                    <span className="bar-label">{row.name}</span>
                    <span className="bar-track"><span className="bar-fill" style={{ width: `${(row.amount / maxRevenue) * 100}%` }} /></span>
                    <strong className="bar-value">{money(row.amount)}</strong>
                  </li>
                ))}
              </ul>
            ) : <p>No delivered orders yet.</p>}
          </section>

          <section className="surface-card page-stack">
            <div className="page-heading">
              <div>
                <h2>Most ordered menu items</h2>
                <p className="muted">Cancelled orders are not counted.</p>
              </div>
              <label>
                Show top
                <select value={limit} onChange={event => setLimit(Number(event.target.value))}>
                  {limitOptions.map(option => <option key={option} value={option}>{option}</option>)}
                </select>
              </label>
            </div>
            {data.topRows.length ? (
              <ol className="bar-list">
                {data.topRows.map(row => (
                  <li key={row.id}>
                    <span className="bar-label">
                      {row.name}
                      {row.restaurantName && !isOwner && <small className="muted"> · {row.restaurantName}</small>}
                    </span>
                    <span className="bar-track"><span className="bar-fill" style={{ width: `${(row.quantity / maxQuantity) * 100}%` }} /></span>
                    <strong className="bar-value">{row.quantity}</strong>
                  </li>
                ))}
              </ol>
            ) : <p>No orders yet.</p>}
          </section>
        </>
      )}
    </section>
  )
}

export default ReportsPage
