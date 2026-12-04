import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router'
import { apiRequest, jsonRequest } from '../api/client.js'
import { useAuth } from '../auth/useAuth.js'

// What a delivery can move to next, and the button label for it.
// "unassigned" -> "assigned" happens by assigning a driver, not through the status endpoint.
const nextStep = {
  assigned: { status: 'picked up', label: 'Mark as picked up' },
  'picked up': { status: 'delivered', label: 'Mark as delivered' },
}

// The API has no "list deliveries" endpoint, so each user keeps a list of the delivery
// ids they created or looked up in this browser, and the page loads them one by one.
function storageKey(userId) {
  return `tracked_deliveries:${userId}`
}

function readTracked(userId) {
  try {
    const stored = JSON.parse(localStorage.getItem(storageKey(userId)))
    return Array.isArray(stored) ? stored : []
  } catch {
    return []
  }
}

function writeTracked(userId, ids) {
  try {
    localStorage.setItem(storageKey(userId), JSON.stringify(ids))
  } catch {
    // Storage can be unavailable (private mode); the list just won't survive a reload.
  }
}

function without(object, key) {
  return Object.fromEntries(Object.entries(object).filter(([entryKey]) => entryKey !== key))
}

function formatTime(value) {
  return value ? new Date(value).toLocaleString() : '—'
}

function DeliveriesPage() {
  const { user } = useAuth()
  const isAdmin = user.role === 'admin'
  const isDriver = user.role === 'driver'
  const canCreate = user.role === 'restaurant_owner' || isAdmin

  const [trackedIds, setTrackedIds] = useState(() => readTracked(user.id))
  const [deliveries, setDeliveries] = useState({})
  const [loadErrors, setLoadErrors] = useState({})
  const [readyOrders, setReadyOrders] = useState([])
  const [selectedOrderId, setSelectedOrderId] = useState('')
  const [lookupId, setLookupId] = useState('')
  const [driverInputs, setDriverInputs] = useState({})
  const [isLoading, setIsLoading] = useState(true)
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [busyId, setBusyId] = useState('')
  const [creating, setCreating] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const fetchDeliveries = useCallback(async ids => {
    const results = await Promise.allSettled(ids.map(id => apiRequest(`/api/deliveries/${id}`)))
    const found = {}
    const failed = {}
    results.forEach((result, index) => {
      if (result.status === 'fulfilled') found[ids[index]] = result.value
      else failed[ids[index]] = result.reason.message
    })
    return { found, failed }
  }, [])

  const loadReadyOrders = useCallback(async () => {
    const params = new URLSearchParams({ order_status: 'ready' })
    if (user.role === 'restaurant_owner') {
      const restaurant = await apiRequest('/api/restaurants/me')
      params.set('restaurant_id', restaurant.id)
    }
    return apiRequest(`/api/orders?${params}`)
  }, [user.role])

  useEffect(() => {
    let active = true
    fetchDeliveries(readTracked(user.id)).then(({ found, failed }) => {
      if (!active) return
      setDeliveries(found)
      setLoadErrors(failed)
      setIsLoading(false)
    })
    return () => { active = false }
  }, [fetchDeliveries, user.id])

  useEffect(() => {
    if (!canCreate) return undefined
    let active = true
    loadReadyOrders()
      .then(orders => {
        if (active) setReadyOrders(orders)
      })
      .catch(loadError => {
        if (active) setError(loadError.message)
      })
    return () => { active = false }
  }, [canCreate, loadReadyOrders])

  function track(delivery) {
    setDeliveries(current => ({ ...current, [delivery.id]: delivery }))
    setLoadErrors(current => without(current, delivery.id))
    setTrackedIds(current => {
      if (current.includes(delivery.id)) return current
      const next = [delivery.id, ...current]
      writeTracked(user.id, next)
      return next
    })
  }

  function untrack(id) {
    setTrackedIds(current => {
      const next = current.filter(trackedId => trackedId !== id)
      writeTracked(user.id, next)
      return next
    })
    setDeliveries(current => without(current, id))
    setLoadErrors(current => without(current, id))
  }

  function startAction() {
    setError('')
    setNotice('')
  }

  async function refreshAll() {
    startAction()
    setIsRefreshing(true)
    try {
      const { found, failed } = await fetchDeliveries(trackedIds)
      setDeliveries(found)
      setLoadErrors(failed)
      if (canCreate) setReadyOrders(await loadReadyOrders())
    } catch (refreshError) {
      setError(refreshError.message)
    } finally {
      setIsRefreshing(false)
    }
  }

  async function createDelivery(event) {
    event.preventDefault()
    startAction()
    setCreating(true)
    try {
      const delivery = await apiRequest('/api/deliveries', jsonRequest('POST', { order_id: selectedOrderId }))
      track(delivery)
      setSelectedOrderId('')
      setReadyOrders(await loadReadyOrders())
      setNotice('Delivery created. It is waiting for a driver.')
    } catch (createError) {
      setError(createError.message)
    } finally {
      setCreating(false)
    }
  }

  async function lookupDelivery(event) {
    event.preventDefault()
    startAction()
    const id = lookupId.trim()
    if (!id) return
    setBusyId(id)
    try {
      track(await apiRequest(`/api/deliveries/${id}`))
      setLookupId('')
    } catch (lookupError) {
      setError(lookupError.message)
    } finally {
      setBusyId('')
    }
  }

  async function assignDriver(event, delivery) {
    event.preventDefault()
    startAction()
    setBusyId(delivery.id)
    try {
      const updated = await apiRequest(
        `/api/deliveries/${delivery.id}/driver`,
        jsonRequest('PATCH', { driver_id: (driverInputs[delivery.id] || '').trim() }),
      )
      track(updated)
      setDriverInputs(current => ({ ...current, [delivery.id]: '' }))
      setNotice('Driver assigned.')
    } catch (assignError) {
      setError(assignError.message)
    } finally {
      setBusyId('')
    }
  }

  async function advanceStatus(delivery) {
    startAction()
    setBusyId(delivery.id)
    try {
      const updated = await apiRequest(
        `/api/deliveries/${delivery.id}/status`,
        jsonRequest('PATCH', { status: nextStep[delivery.status].status }),
      )
      track(updated)
      setNotice(`Delivery marked as ${updated.status}.`)
    } catch (statusError) {
      setError(statusError.message)
    } finally {
      setBusyId('')
    }
  }

  const activeOrderIds = new Set(
    Object.values(deliveries).filter(delivery => delivery.status !== 'delivered').map(delivery => delivery.order_id),
  )
  const availableOrders = readyOrders.filter(order => !activeOrderIds.has(order.order_id))
  const shownIds = trackedIds.filter(id => deliveries[id] || loadErrors[id])

  return (
    <section className="page-stack">
      <header className="page-heading">
        <div>
          <p className="eyebrow">{isDriver ? 'Driver' : 'Delivery management'}</p>
          <h1>Deliveries</h1>
        </div>
        <button className="secondary-button" type="button" onClick={refreshAll} disabled={isRefreshing || isLoading}>
          {isRefreshing ? 'Refreshing…' : 'Refresh'}
        </button>
      </header>
      {notice && <p className="success-message" role="status">{notice}</p>}
      {error && <p className="error-message" role="alert">{error}</p>}

      {canCreate && (
        <section>
          <h2>Create a delivery</h2>
          <form className="form-card form-grid" onSubmit={createDelivery}>
            <label>
              Ready order
              <select value={selectedOrderId} onChange={event => setSelectedOrderId(event.target.value)} required>
                <option value="">{availableOrders.length ? 'Choose an order…' : 'No ready orders'}</option>
                {availableOrders.map(order => (
                  <option key={order.order_id} value={order.order_id}>
                    {order.order_id.slice(0, 8)} · {order.restaurant_name} · {order.customer_name} · ${Number(order.total).toFixed(2)}
                  </option>
                ))}
              </select>
            </label>
            <button type="submit" disabled={creating || !selectedOrderId}>
              {creating ? 'Creating…' : 'Create delivery'}
            </button>
          </form>
        </section>
      )}

      <section>
        <h2>Find a delivery</h2>
        <form className="form-card form-grid" onSubmit={lookupDelivery}>
          <label>
            Delivery ID
            <input value={lookupId} onChange={event => setLookupId(event.target.value)} placeholder="Paste a delivery id" required />
          </label>
          <button type="submit" disabled={Boolean(busyId) && busyId === lookupId.trim()}>Add to my list</button>
        </form>
        <p className="muted">
          Deliveries you create or look up are saved in this browser so you can come back to them.
        </p>
      </section>

      <section className="page-stack">
        <h2>My deliveries</h2>
        {isLoading ? <p role="status">Loading deliveries…</p> : shownIds.length ? (
          <ul className="card-list">
            {shownIds.map(id => {
              const delivery = deliveries[id]
              if (!delivery) {
                return (
                  <li className="surface-card" key={id}>
                    <p>Delivery <code>{id}</code></p>
                    <p className="error-message" role="alert">{loadErrors[id]}</p>
                    <button className="secondary-button" type="button" onClick={() => untrack(id)}>Remove from list</button>
                  </li>
                )
              }
              const step = nextStep[delivery.status]
              const busy = busyId === delivery.id
              const canAssign = isAdmin && (delivery.status === 'unassigned' || delivery.status === 'assigned')
              return (
                <li className="surface-card page-stack" key={id}>
                  <div className="order-heading">
                    <div>
                      <h3>Delivery {delivery.id.slice(0, 8)}</h3>
                      <p>Order <Link to={`/orders/${delivery.order_id}`}>{delivery.order_id.slice(0, 8)}</Link></p>
                    </div>
                    <span className={`status-badge status-${delivery.status.replace(' ', '-')}`}>{delivery.status}</span>
                  </div>
                  <dl className="account-summary">
                    <div><dt>Driver</dt><dd>{delivery.driver_id ? <code>{delivery.driver_id}</code> : 'Not assigned yet'}</dd></div>
                    <div><dt>Started</dt><dd>{formatTime(delivery.start_time)}</dd></div>
                    <div><dt>Delivered</dt><dd>{formatTime(delivery.end_time)}</dd></div>
                  </dl>
                  {canAssign && (
                    <form className="input-row" onSubmit={event => assignDriver(event, delivery)}>
                      <label>
                        {delivery.driver_id ? 'Change driver' : 'Assign driver'}
                        <input
                          value={driverInputs[delivery.id] || ''}
                          onChange={event => setDriverInputs(current => ({ ...current, [delivery.id]: event.target.value }))}
                          placeholder="Driver user id"
                          required
                        />
                      </label>
                      <button type="submit" disabled={busy}>{busy ? 'Saving…' : delivery.driver_id ? 'Change' : 'Assign'}</button>
                    </form>
                  )}
                  <div className="button-row">
                    {step && (isDriver || isAdmin) && (
                      <button type="button" disabled={busy} onClick={() => advanceStatus(delivery)}>{step.label}</button>
                    )}
                    <button className="secondary-button" type="button" onClick={() => untrack(delivery.id)}>Remove from list</button>
                  </div>
                  {delivery.status === 'unassigned' && !isAdmin && (
                    <p className="muted">Waiting for an admin to assign a driver.</p>
                  )}
                </li>
              )
            })}
          </ul>
        ) : (
          <div className="surface-card">
            <p>No deliveries in your list yet.{canCreate ? ' Create one from a ready order above.' : ' Paste a delivery id above to add it.'}</p>
          </div>
        )}
      </section>
    </section>
  )
}

export default DeliveriesPage
