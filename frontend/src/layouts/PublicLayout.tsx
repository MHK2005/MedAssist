import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { Icon } from '@/components/ui/Icon'
import { useAuth } from '@/hooks/useAuth'
import { cn } from '@/utils/cn'
import { dashboardPathFor } from '@/utils/dashboardPath'

const publicLinks = [
  { to: '/find-doctors', label: 'Find doctors' },
  { to: '/ai-diagnosis', label: 'AI diagnosis' },
  { to: '/about', label: 'About' },
]

export function PublicLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  function handleLogout() {
    logout()
    navigate('/', { replace: true })
  }

  return (
    <div className="flex min-h-full flex-col">
      <header className="glass sticky top-0 z-20 rounded-none border-x-0 border-t-0">
        <nav className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-6 py-3">
          <Link to="/" className="flex items-center gap-2 text-lg font-extrabold text-white">
            <span className="grad-bg flex size-9 items-center justify-center rounded-xl text-white shadow-lg shadow-indigo-900/40">
              <Icon name="pulse" className="size-5" />
            </span>
            <span>MedAssist</span>
          </Link>

          <ul className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm font-medium">
            {publicLinks.map((link) => (
              <li key={link.to}>
                <NavLink
                  to={link.to}
                  className={({ isActive }) =>
                    cn('hover:text-white', isActive ? 'font-semibold text-white underline decoration-violet-300 decoration-2 underline-offset-8' : 'text-ink-600')
                  }
                >
                  {link.label}
                </NavLink>
              </li>
            ))}

            {user ? (
              <>
                <li>
                  <Link to={dashboardPathFor(user.role)} className="text-ink-600 hover:text-white">
                    Dashboard
                  </Link>
                </li>
                <li>
                  <Button variant="secondary" onClick={handleLogout}>
                    Log out
                  </Button>
                </li>
              </>
            ) : (
              <>
                <li>
                  <NavLink to="/login" className="text-ink-600 hover:text-white">
                    Log in
                  </NavLink>
                </li>
                <li>
                  <NavLink to="/doctor/register" className="text-ink-600 hover:text-white">
                    For doctors
                  </NavLink>
                </li>
                <li>
                  <Link to="/register">
                    <Button>Register</Button>
                  </Link>
                </li>
              </>
            )}
          </ul>
        </nav>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-6 py-10">
        <Outlet />
      </main>

      <footer className="border-t border-white/10 px-6 py-5 text-center text-xs text-ink-600">
        University final year project. Not a medical service.
      </footer>
    </div>
  )
}
