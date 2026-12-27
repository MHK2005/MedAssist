import { Role, type User } from '@/types'

/** Where a role lands by default. */
export function dashboardPathFor(role: Role): string {
  switch (role) {
    case Role.Doctor:
      return '/doctor/dashboard'
    case Role.Admin:
      return '/admin/dashboard'
    default:
      return '/patient/dashboard'
  }
}

/**
 * Where a signed-in person lands after login, given who they are.
 *
 * A doctor is sent by verification status: a live doctor to the dashboard,
 * everyone else to the status page for their situation (pending, more
 * information needed, rejected, suspended, credentials expired).
 * This only chooses a page. What a doctor may actually do is decided by the API.
 */
export function landingPathFor(user: User): string {
  if (user.role === Role.Doctor) {
    return user.doctor_profile?.application_status === 'active'
      ? '/doctor/dashboard'
      : '/doctor/application'
  }
  return dashboardPathFor(user.role)
}
