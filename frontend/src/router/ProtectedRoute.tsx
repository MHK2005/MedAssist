import { Navigate, Outlet, useLocation } from 'react-router-dom'

import { useAuth } from '@/hooks/useAuth'
import type { Role } from '@/types'
import { dashboardPathFor } from '@/utils/dashboardPath'

interface ProtectedRouteProps {
  allow: Role[]
}

/**
 * Route guard.
 *
 * This is convenience, not security. It stops a signed-out person seeing
 * an empty dashboard and stops a patient wandering into doctor screens.
 * It does not protect data: anyone can edit the bundle in devtools. The
 * real boundary is require_role on the API, and that is where the tests
 * that matter live.
 */
export function ProtectedRoute({ allow }: ProtectedRouteProps) {
  const { user, isLoading } = useAuth()
  const location = useLocation()

  if (isLoading) {
    return <p className="p-8 text-sm text-ink-600">Checking your session…</p>
  }

  if (!user) {
    // Remember where they were headed so login can send them back.
    return <Navigate to="/login" state={{ from: location.pathname }} replace />
  }

  if (!allow.includes(user.role)) {
    return <Navigate to={dashboardPathFor(user.role)} replace />
  }

  // A doctor who is not verified, or who was suspended or expired, only
  // reaches the pages that explain their situation. The API refuses the
  // rest anyway; this just avoids showing screens that cannot work.
  if (user.role === 'doctor') {
    const status = user.doctor_profile?.application_status
    if (status !== 'active') {
      const open =
        status === 'suspended'
          ? ['/doctor/application']
          : ['/doctor/application', '/doctor/profile', '/doctor/availability']
      if (!open.includes(location.pathname)) {
        return <Navigate to="/doctor/application" replace />
      }
    }
  }

  return <Outlet />
}
