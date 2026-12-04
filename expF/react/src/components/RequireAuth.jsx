import { Navigate, Outlet } from 'react-router'
import { useAuth } from '../auth/useAuth.js'

export default function RequireAuth({ allowedRoles }) {
  const { user, status, authError } = useAuth()

  if (status === 'loading') return <p role="status">Checking your session…</p>
  if (status === 'error') return <p role="alert">{authError}</p>
  if (!user) return <Navigate to="/login" replace />
  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return <Navigate to="/" replace />
  }

  return <Outlet />
}
