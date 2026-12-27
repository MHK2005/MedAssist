import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { PasswordField, TextField } from '@/components/ui/Field'
import { FormError } from '@/components/ui/FormError'
import { Icon } from '@/components/ui/Icon'
import { useAuth } from '@/hooks/useAuth'
import { ApiError } from '@/services/apiClient'
import { landingPathFor } from '@/utils/dashboardPath'

export function DoctorLogin() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [remember, setRemember] = useState(false)
  const [errors, setErrors] = useState<{ email?: string; password?: string }>({})
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const found: typeof errors = {}
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email.trim())) found.email = 'Enter a valid email address.'
    if (!password) found.password = 'Enter your password.'
    setErrors(found)
    if (found.email || found.password) return

    setError(null)
    setBusy(true)
    try {
      const user = await login(email.trim(), password, { expectRole: 'doctor', remember })
      navigate(landingPathFor(user), { replace: true })
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : 'Could not reach the server. Check that the backend is running.',
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto max-w-md pb-12">
      <header className="mb-6 text-center text-white">
        <span className="inline-flex items-center gap-1.5 rounded-full border border-white/30 bg-white/10 px-3 py-1 text-xs font-semibold">
          <Icon name="verified" className="size-4 text-emerald-300" /> PMDC-verified doctors
        </span>
        <h1 className="mt-4 text-3xl font-extrabold">Doctor log in</h1>
        <p className="mt-2 text-sm text-ink-600">Welcome back. Pick up where you left off.</p>
      </header>

      <form onSubmit={handleSubmit} noValidate className="paper space-y-5 p-6 md:p-8">
        <FormError message={error} />
        <TextField label="Email address" type="email" value={email} error={errors.email}
          onChange={(e) => setEmail(e.target.value)} autoComplete="email" />
        <PasswordField label="Password" value={password} error={errors.password}
          onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" />

        <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
          <label className="flex min-h-11 cursor-pointer items-center gap-2">
            <input type="checkbox" className="size-5 accent-indigo-600" checked={remember}
              onChange={(e) => setRemember(e.target.checked)} />
            Remember me
          </label>
          <Link to="/forgot-password" className="font-semibold text-indigo-700 underline">Forgot password?</Link>
        </div>
        <p className="-mt-3 text-xs text-ink-600">
          Without “Remember me” you are signed out when you close the tab. Use it only on your own device.
        </p>

        <Button type="submit" disabled={busy} className="w-full">
          {busy ? 'Signing in…' : 'Log in'}
        </Button>
      </form>

      <p className="mt-6 text-center text-sm text-white/90">
        New to MedAssist?{' '}
        <Link to="/doctor/register" className="font-semibold underline">Register as a Doctor</Link>
      </p>
      <p className="mt-2 text-center text-xs text-ink-600">
        Patient or admin? <Link to="/login" className="underline">Use the main log in</Link>
      </p>
    </div>
  )
}
