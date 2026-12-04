import { useCallback, useEffect, useMemo, useState } from 'react'
import { apiRequest } from '../api/client.js'
import { AuthContext } from './AuthContext.js'

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [status, setStatus] = useState(() => localStorage.getItem('access_token') ? 'loading' : 'unauthenticated')
  const [authError, setAuthError] = useState('')

  const logout = useCallback(() => {
    localStorage.removeItem('access_token')
    setUser(null)
    setAuthError('')
    setStatus('unauthenticated')
  }, [])

  const refreshUser = useCallback(async () => {
    const currentUser = await apiRequest('/api/users/me')
    setUser(currentUser)
    setStatus('authenticated')
    setAuthError('')
    return currentUser
  }, [])

  useEffect(() => {
    let active = true
    const token = localStorage.getItem('access_token')

    function handleUnauthorized() {
      if (active) logout()
    }
    window.addEventListener('auth:unauthorized', handleUnauthorized)

    if (token) {
      apiRequest('/api/users/me')
        .then(currentUser => {
          if (active) {
            setUser(currentUser)
            setStatus('authenticated')
          }
        })
        .catch(error => {
          if (!active) return
          if (error.status === 401) {
            localStorage.removeItem('access_token')
            setStatus('unauthenticated')
          } else {
            setAuthError(error.message)
            setStatus('error')
          }
        })
    }

    return () => {
      active = false
      window.removeEventListener('auth:unauthorized', handleUnauthorized)
    }
  }, [logout])

  const value = useMemo(() => ({
    user,
    status,
    authError,
    refreshUser,
    logout,
    async login(email, password) {
      const body = new URLSearchParams({ username: email, password })
      const result = await apiRequest('/api/token', {
        auth: false,
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body,
      })
      if (!result.access_token) throw new Error('The server did not return an access token.')

      localStorage.setItem('access_token', result.access_token)
      try {
        await refreshUser()
      } catch (error) {
        localStorage.removeItem('access_token')
        setUser(null)
        setStatus('unauthenticated')
        throw error
      }
    },
  }), [authError, logout, refreshUser, status, user])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
