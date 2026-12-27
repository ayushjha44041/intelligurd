import { useEffect, type ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router'
import { refreshSession } from '../lib/api'
import { useAuth } from '../lib/store'
import { ErrorState, Skeleton } from './ui'

/** UI convenience only: the API enforces authorization on every request. */
export default function Protected({ permission, children }: { permission?: string; children: ReactNode }) {
  const { status, user } = useAuth()
  const location = useLocation()

  useEffect(() => {
    if (status === 'unknown') void refreshSession()
  }, [status])

  if (status === 'unknown') return <Skeleton rows={5} />
  if (status === 'error') {
    return <ErrorState message="The server could not be reached." onRetry={() => void refreshSession()} />
  }
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  if (permission && !user.permissions.includes(permission)) {
    return <p role="alert" className="p-8">You do not have permission to view this page.</p>
  }
  return children
}
