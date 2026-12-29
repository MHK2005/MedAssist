import { Menu, X } from 'lucide-react'
import { useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'

import { ChatWidget } from '@/components/diagnosis/ChatWidget'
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
  const [open, setOpen] = useState(false)

  function handleLogout() {
    logout()
    navigate('/', { replace: true })
  }

  return (
    <div className="flex min-h-full flex-col">
      <header className="glass sticky top-0 z-20 rounded-none border-x-0 border-t-0">
        <nav className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-6 py-3">
          <Link to="/" className="flex items-center gap-2 text-lg font-extrabold text-ink-900">
            <span className="grad-bg flex size-9 items-center justify-center rounded-xl text-white shadow-lg shadow-blue-900/15">
              <Icon name="pulse" className="size-5" />
            </span>
            <span>MedAssist</span>
          </Link>

          <button
            type="button"
            className="btn btn-secondary px-2.5 md:hidden"
            aria-label={open ? 'Close menu' : 'Open menu'}
            aria-expanded={open}
            aria-controls="site-menu"
            onClick={() => setOpen((value) => !value)}
          >
            {open ? <X className="size-5" /> : <Menu className="size-5" />}
          </button>

          {/* A drop-down list on phones, one row from tablet width up. Any click closes it. */}
          <ul
            id="site-menu"
            onClick={() => setOpen(false)}
            className={cn(
              'w-full flex-col items-stretch gap-1 text-sm font-medium [&_a]:flex [&_a]:min-h-11 [&_a]:items-center md:flex md:w-auto md:flex-row md:items-center md:gap-x-5',
              open ? 'flex animate-rise' : 'hidden',
            )}
          >
            {publicLinks.map((link) => (
              <li key={link.to}>
                <NavLink
                  to={link.to}
                  className={({ isActive }) =>
                    cn('hover:text-ink-900', isActive ? 'font-semibold text-ink-900 underline decoration-blue-300 decoration-2 underline-offset-8' : 'text-ink-600')
                  }
                >
                  {link.label}
                </NavLink>
              </li>
            ))}

            {user ? (
              <>
                <li>
                  <Link to={dashboardPathFor(user.role)} className="text-ink-600 hover:text-ink-900">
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
                  <NavLink to="/login" className="text-ink-600 hover:text-ink-900">
                    Log in
                  </NavLink>
                </li>
                <li>
                  <NavLink to="/doctor/register" className="text-ink-600 hover:text-ink-900">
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

      <ChatWidget />

      <footer className="border-t border-ink-300 px-6 py-5 text-center text-xs text-ink-600">
        University final year project. Not a medical service.
      </footer>
    </div>
  )
}
