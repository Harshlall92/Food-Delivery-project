import { Navigate } from 'react-router'
import { useAuth } from '../auth/useAuth.js'

export default function IndexRedirect() {
  const { user, status, authError } = useAuth()
  if (status === 'loading') return <p role="status">Checking your session…</p>
  if (status === 'error') return <p role="alert">{authError}</p>
  if (!user) return <Navigate to="/login" replace />
  if (user.role === 'customer') return <Navigate to="/restaurants" replace />
  if (user.role === 'restaurant_owner') return <Navigate to="/owner" replace />
  if (user.role === 'driver') return <Navigate to="/deliveries" replace />
  return <Navigate to="/admin" replace />
}
