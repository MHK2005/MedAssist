import { NavLink, Outlet, useNavigate } from 'react-router-dom'

import { ChatWidget } from '@/components/diagnosis/ChatWidget'
import { Button } from '@/components/ui/Button'
import { Icon, type IconName } from '@/components/ui/Icon'
import { NotificationBell } from '@/components/ui/NotificationBell'
import { useAuth } from '@/hooks/useAuth'
import { cn } from '@/utils/cn'

interface DashboardLayoutProps {
  links: Array<{ to: string; label: string }>
}

const LINK_ICONS: Record<string, IconName> = {
  overview: 'dashboard',
  appointments: 'calendar',
  'assessment history': 'history',
  'medical records': 'file',
  'my application': 'clipboard',
  'verification status': 'clipboard',
  'my profile': 'user',
  profile: 'user',
  availability: 'clock',
}

/** Shell for the signed-in areas. Rendered inside ProtectedRoute, so
 *  `user` is always present by the time this runs. On small screens the
 *  sidebar becomes a scrolling bar across the top. */
export function DashboardLayout({ links }: DashboardLayoutProps) {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  // Doctors who are not live only see the pages that work for them.
  const status = user?.doctor_profile?.application_status
  const visible =
    user?.role === 'doctor' && status !== 'active'
      ? links.filter((l) =>
          status === 'suspended'
            ? l.to === '/doctor/application'
            : ['/doctor/application', '/doctor/profile', '/doctor/availability'].includes(l.to),
        )
      : links

  function handleLogout() {
    logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="flex min-h-full flex-col md:flex-row">
      <aside className="glass flex shrink-0 flex-col gap-3 rounded-none border-x-0 border-t-0 px-4 py-4 md:sticky md:top-0 md:h-screen md:w-60 md:border-b-0 md:border-r md:py-6">
        <div className="flex items-center justify-between gap-2 md:mb-4">
          <p className="flex items-center gap-2 text-sm font-bold capitalize text-ink-900">
            <span className="grad-bg flex size-9 items-center justify-center rounded-xl text-white shadow-lg shadow-blue-900/15">
              <Icon name="pulse" className="size-5" />
            </span>
            {user?.role} area
          </p>
          <div className="flex items-center gap-2">
            <NotificationBell />
            <Button variant="secondary" onClick={handleLogout} className="md:hidden">
              Log out
            </Button>
          </div>
        </div>

        <ul className="flex flex-1 gap-1 overflow-x-auto text-sm md:flex-col md:overflow-visible">
          {visible.map((link) => (
            <li key={link.to} className="shrink-0">
              <NavLink
                to={link.to}
                end
                className={({ isActive }) =>
                  cn(
                    'flex min-h-11 items-center gap-3 rounded-xl px-3 py-2.5 font-medium transition-colors',
                    isActive
                      ? 'bg-accent-600/10 text-ink-900 shadow-[inset_3px_0_0_#1d4ed8]'
                      : 'text-ink-600 hover:bg-accent-600/5 hover:text-ink-900',
                  )
                }
              >
                <Icon name={LINK_ICONS[link.label.toLowerCase()] ?? 'dashboard'} className="size-5" />
                {link.label}
              </NavLink>
            </li>
          ))}
        </ul>

        <Button variant="secondary" onClick={handleLogout} className="hidden md:inline-flex">
          Log out
        </Button>
      </aside>

      <ChatWidget />

      <main className="min-w-0 flex-1 px-4 py-8 md:px-8 md:py-10">
        <Outlet />
      </main>
    </div>
  )
}
