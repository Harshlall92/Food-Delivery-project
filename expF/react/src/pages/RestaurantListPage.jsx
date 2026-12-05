import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { apiRequest } from '../api/client.js'

function RestaurantListPage() {
  const [restaurants, setRestaurants] = useState([])
  const [searchName, setSearchName] = useState('')
  const [cuisine, setCuisine] = useState('')
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')

  async function loadRestaurants(path = '/api/restaurants') {
    try {
      setRestaurants(await apiRequest(path))
      setError('')
    } catch (loadError) {
      setError(loadError.message)
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => {
    let active = true
    apiRequest('/api/restaurants')
      .then(data => {
        if (active) setRestaurants(data)
      })
      .catch(loadError => {
        if (active) setError(loadError.message)
      })
      .finally(() => {
        if (active) setIsLoading(false)
      })
    return () => { active = false }
  }, [])

  function submitFilter(event, kind) {
    event.preventDefault()
    setIsLoading(true)
    setError('')
    const value = kind === 'search' ? searchName.trim() : cuisine.trim()
    if (!value) {
      loadRestaurants()
      return
    }
    const params = new URLSearchParams(kind === 'search' ? { name: value } : { cuisine: value })
    loadRestaurants(`/api/restaurants/${kind === 'search' ? 'search' : 'filter'}?${params}`)
  }

  function showAllRestaurants() {
    setIsLoading(true)
    setError('')
    loadRestaurants()
  }

  return (
    <section className="page-stack">
      <header className="page-heading">
        <div>
          <p className="eyebrow">Find something delicious</p>
          <h1>Restaurants</h1>
        </div>
      </header>

      <div className="filter-grid">
        <form className="inline-form" onSubmit={event => submitFilter(event, 'search')}>
          <label htmlFor="restaurant-search">Search by name</label>
          <div className="input-row">
            <input id="restaurant-search" value={searchName} onChange={event => setSearchName(event.target.value)} />
            <button type="submit">Search</button>
          </div>
        </form>
        <form className="inline-form" onSubmit={event => submitFilter(event, 'cuisine')}>
          <label htmlFor="cuisine-filter">Filter by cuisine</label>
          <div className="input-row">
            <input id="cuisine-filter" value={cuisine} onChange={event => setCuisine(event.target.value)} />
            <button type="submit">Filter</button>
          </div>
        </form>
      </div>

      <button className="text-button" type="button" onClick={showAllRestaurants}>Show all restaurants</button>
      {error && <p className="error-message" role="alert">{error}</p>}
      {isLoading ? <p role="status">Loading restaurants…</p> : (
        restaurants.length ? (
          <ul className="restaurant-grid">
            {restaurants.map(restaurant => (
              <li className="surface-card restaurant-card" key={restaurant.id}>
                <p className="eyebrow">{restaurant.cuisine}</p>
                <h2>{restaurant.name}</h2>
                <p>{restaurant.address}</p>
                <Link className="button-link" to={`/restaurants/${restaurant.id}`}>View menu</Link>
              </li>
            ))}
          </ul>
        ) : !error && <p>No restaurants matched. Try another search or cuisine.</p>
      )}
    </section>
  )
}

export default RestaurantListPage
