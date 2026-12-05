import { useState } from 'react'
import { apiRequest, jsonRequest } from '../api/client.js'
import { useAuth } from '../auth/useAuth.js'

const provinces = ['AB', 'BC', 'MB', 'NB', 'NL', 'NS', 'NT', 'NU', 'ON', 'PE', 'QC', 'SK', 'YT']

const blankAddress = {
  label: 'Home',
  address_line_1: '',
  address_line_2: '',
  city: '',
  province: 'ON',
  postal_code: '',
}

function AddressFields({ value, onChange }) {
  function update(event) {
    onChange(current => ({ ...current, [event.target.name]: event.target.value }))
  }

  return (
    <>
      <label>Label<input name="label" value={value.label} onChange={update} required maxLength={50} /></label>
      <label>Address line 1<input name="address_line_1" value={value.address_line_1} onChange={update} required maxLength={120} /></label>
      <label>Address line 2<input name="address_line_2" value={value.address_line_2} onChange={update} maxLength={120} /></label>
      <label>City<input name="city" value={value.city} onChange={update} required maxLength={50} /></label>
      <label>
        Province
        <select name="province" value={value.province} onChange={update}>
          {provinces.map(province => <option key={province}>{province}</option>)}
        </select>
      </label>
      <label>Postal code<input name="postal_code" value={value.postal_code} onChange={update} required placeholder="A1A 1A1" /></label>
    </>
  )
}

function ViewAccountPage() {
  const { user, refreshUser } = useAuth()
  const [profile, setProfile] = useState({
    first_name: user.first_name,
    last_name: user.last_name,
    email: user.email,
  })
  const [address, setAddress] = useState(blankAddress)
  const [editingAddressLabel, setEditingAddressLabel] = useState('')
  const [editingAddress, setEditingAddress] = useState(blankAddress)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [saving, setSaving] = useState(false)

  const roleLabels = {
    customer: 'Customer',
    restaurant_owner: 'Restaurant Owner',
    admin: 'Administrator',
    driver: 'Driver',
  }
  const profilePrefixes = { customer: 'c', restaurant_owner: 'r', driver: 'd' }
  const profileEndpoint = `/api/users/${profilePrefixes[user.role]}/${user.id}`

  async function saveProfile(event) {
    event.preventDefault()
    setError('')
    setNotice('')
    setSaving(true)
    try {
      await apiRequest(profileEndpoint, jsonRequest('PATCH', profile))
      await refreshUser()
      setNotice('Profile updated.')
    } catch (saveError) {
      setError(saveError.message)
    } finally {
      setSaving(false)
    }
  }

  async function saveAddress(event, values, oldLabel = '') {
    event.preventDefault()
    setError('')
    setNotice('')
    setSaving(true)
    const payload = {
      ...values,
      address_line_2: values.address_line_2.trim() || null,
      country: 'Canada',
    }
    const endpoint = oldLabel
      ? `/api/users/c/${user.id}/${encodeURIComponent(oldLabel)}`
      : `/api/users/c/${user.id}`

    try {
      await apiRequest(endpoint, jsonRequest(oldLabel ? 'PATCH' : 'POST', payload))
      await refreshUser()
      setAddress(blankAddress)
      setEditingAddressLabel('')
      setNotice(oldLabel ? 'Address updated.' : 'Address added.')
    } catch (saveError) {
      setError(saveError.message)
    } finally {
      setSaving(false)
    }
  }

  function beginAddressEdit(savedAddress) {
    setEditingAddressLabel(savedAddress.label)
    setEditingAddress({
      ...savedAddress,
      address_line_2: savedAddress.address_line_2 || '',
    })
  }

  return (
    <section className="page-stack">
      <h1>My account</h1>
      <dl className="account-summary">
        <dt>Account type</dt><dd>{roleLabels[user.role] || 'User'}</dd>
        <dt>Status</dt><dd>{user.active ? 'Active' : 'Inactive'}</dd>
      </dl>

      {user.role !== 'admin' && (
        <section>
          <h2>Profile</h2>
          <form className="form-card form-grid" onSubmit={saveProfile}>
            <label>First name<input value={profile.first_name} onChange={event => setProfile({ ...profile, first_name: event.target.value })} required /></label>
            <label>Last name<input value={profile.last_name} onChange={event => setProfile({ ...profile, last_name: event.target.value })} required /></label>
            <label>Email<input type="email" value={profile.email} onChange={event => setProfile({ ...profile, email: event.target.value })} required /></label>
            <button type="submit" disabled={saving}>{saving ? 'Saving…' : 'Save profile'}</button>
          </form>
        </section>
      )}

      {user.role === 'customer' && (
        <section className="page-stack">
          <h2>Saved addresses</h2>
          {user.addresses?.length ? (
            <ul className="card-list">
              {user.addresses.map(savedAddress => (
                <li className="surface-card" key={savedAddress.label}>
                  {editingAddressLabel === savedAddress.label ? (
                    <form className="form-grid" onSubmit={event => saveAddress(event, editingAddress, editingAddressLabel)}>
                      <AddressFields value={editingAddress} onChange={setEditingAddress} />
                      <div className="button-row">
                        <button type="submit" disabled={saving}>Save address</button>
                        <button type="button" className="secondary-button" onClick={() => setEditingAddressLabel('')}>Cancel</button>
                      </div>
                    </form>
                  ) : (
                    <>
                      <h3>{savedAddress.label}</h3>
                      <address>
                        {savedAddress.address_line_1}{savedAddress.address_line_2 && `, ${savedAddress.address_line_2}`}
                        <br />{savedAddress.city}, {savedAddress.province} {savedAddress.postal_code}
                        <br />{savedAddress.country}
                      </address>
                      <button type="button" className="secondary-button" onClick={() => beginAddressEdit(savedAddress)}>Edit address</button>
                    </>
                  )}
                </li>
              ))}
            </ul>
          ) : <p>No saved addresses yet.</p>}

          <h3>Add an address</h3>
          <form className="form-card form-grid" onSubmit={event => saveAddress(event, address)}>
            <AddressFields value={address} onChange={setAddress} />
            <button type="submit" disabled={saving}>{saving ? 'Saving…' : 'Add address'}</button>
          </form>
        </section>
      )}

      {error && <p className="error-message" role="alert">{error}</p>}
      {notice && <p className="success-message" role="status">{notice}</p>}
    </section>
  )
}

export default ViewAccountPage