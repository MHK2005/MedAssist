import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { PasswordField, TextField } from '@/components/ui/Field'
import { FormError } from '@/components/ui/FormError'
import { ApiError } from '@/services/apiClient'
import { forgotPassword, resetPassword, verifyEmail } from '@/services/auth'

function Shell({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="mx-auto max-w-md pb-12">
      <h1 className="mb-6 text-center text-3xl font-extrabold text-white">{title}</h1>
      <div className="paper space-y-5 p-6 md:p-8">{children}</div>
    </div>
  )
}

export function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [done, setDone] = useState<{ message: string; link: string | null } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    setBusy(true)
    try {
      const result = await forgotPassword(email.trim())
      setDone({ message: result.message, link: result.dev_reset_link })
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not reach the server.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <Shell title="Forgot password">
      {done ? (
        <div className="space-y-3 text-sm">
          <p role="status" className="font-medium">{done.message}</p>
          {done.link && (
            <p className="rounded-xl bg-amber-50 p-3 text-amber-900">
              Development mode: no mail server is configured, so here is the link:{' '}
              <a href={done.link} className="break-all font-semibold underline">Reset my password</a>
            </p>
          )}
          <Link to="/doctor/login" className="font-semibold text-indigo-700 underline">Back to log in</Link>
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-5">
          <p className="text-sm text-ink-600">Enter your email and we will send a link to choose a new password.</p>
          <FormError message={error} />
          <TextField label="Email address" type="email" value={email} required
            onChange={(e) => setEmail(e.target.value)} autoComplete="email" />
          <Button type="submit" disabled={busy} className="w-full">{busy ? 'Sending…' : 'Send reset link'}</Button>
        </form>
      )}
    </Shell>
  )
}

export function ResetPassword() {
  const [params] = useSearchParams()
  const token = params.get('token') ?? ''
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [done, setDone] = useState(false)
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (password.length < 8 || !/[a-zA-Z]/.test(password) || !/\d/.test(password)) {
      return setError('Use at least 8 characters with letters and numbers.')
    }
    if (password !== confirm) return setError('The passwords do not match.')
    setError(null)
    setBusy(true)
    try {
      await resetPassword(token, password)
      setDone(true)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not reach the server.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <Shell title="Choose a new password">
      {done ? (
        <p role="status" className="text-sm">
          Your password was changed. <Link to="/doctor/login" className="font-semibold text-indigo-700 underline">Log in</Link>
        </p>
      ) : !token ? (
        <p className="text-sm text-alert-600">This link is missing its token. Request a new one.</p>
      ) : (
        <form onSubmit={submit} className="space-y-5">
          <FormError message={error} />
          <PasswordField label="New password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" />
          <PasswordField label="Confirm new password" value={confirm} onChange={(e) => setConfirm(e.target.value)} autoComplete="new-password" />
          <Button type="submit" disabled={busy} className="w-full">{busy ? 'Saving…' : 'Change password'}</Button>
        </form>
      )}
    </Shell>
  )
}

export function VerifyEmail() {
  const [params] = useSearchParams()
  const token = params.get('token') ?? ''
  const [state, setState] = useState<'working' | 'ok' | 'failed'>(token ? 'working' : 'failed')
  const [message, setMessage] = useState('This link is missing its token.')
  const ran = useRef(false)

  useEffect(() => {
    if (!token || ran.current) return
    ran.current = true // the token is single-use; do not spend it twice in dev double-render
    verifyEmail(token)
      .then(() => setState('ok'))
      .catch((caught) => {
        setMessage(caught instanceof ApiError ? caught.message : 'Could not reach the server.')
        setState('failed')
      })
  }, [token])

  return (
    <Shell title="Email verification">
      {state === 'working' && <p role="status" className="text-sm">Checking your link…</p>}
      {state === 'ok' && (
        <p role="status" className="text-sm">
          Your email address is verified. <Link to="/doctor/login" className="font-semibold text-indigo-700 underline">Continue</Link>
        </p>
      )}
      {state === 'failed' && <p role="alert" className="text-sm text-alert-600">{message}</p>}
    </Shell>
  )
}
