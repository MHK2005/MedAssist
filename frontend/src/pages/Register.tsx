import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { FormError } from '@/components/ui/FormError'
import { Input } from '@/components/ui/Input'
import { useAuth } from '@/hooks/useAuth'
import { ApiError } from '@/services/apiClient'
import { cn } from '@/utils/cn'
import { dashboardPathFor } from '@/utils/dashboardPath'

/** Patient sign-up. Doctors apply through the four-step onboarding instead. */
export function Register() {
  const { register } = useAuth()
  const navigate = useNavigate()

  const [form, setForm] = useState({
    email: '',
    password: '',
    full_name: '',
    phone: '',
    city: '',
    date_of_birth: '',
    gender: '',
  })
  const [error, setError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  function update(field: keyof typeof form) {
    return (event: { target: { value: string } }) =>
      setForm((current) => ({ ...current, [field]: event.target.value }))
  }

  /** Empty optional fields are sent as null, not as empty strings. */
  function optional(value: string): string | null {
    const trimmed = value.trim()
    return trimmed === '' ? null : trimmed
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    setIsSubmitting(true)

    try {
      const { user } = await register({
        role: 'patient',
        email: form.email.trim(),
        password: form.password,
        full_name: form.full_name.trim(),
        phone: optional(form.phone),
        city: optional(form.city),
        date_of_birth: optional(form.date_of_birth),
        gender: optional(form.gender),
      })
      navigate(dashboardPathFor(user.role), { replace: true })
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : 'Could not reach the server. Check that the backend is running.',
      )
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <Card className="mx-auto max-w-xl">
      <h1 className="text-2xl font-semibold">Create an account</h1>

      <div className="mt-4 flex gap-2" role="tablist" aria-label="Account type">
        <button
          type="button"
          role="tab"
          aria-selected="true"
          className={cn(
            'grad-bg min-h-11 rounded-xl border border-transparent px-5 py-2 text-sm font-semibold text-white',
          )}
        >
          Patient
        </button>
        <Link
          to="/doctor/register"
          role="tab"
          aria-selected="false"
          className="flex min-h-11 items-center rounded-xl border border-ink-300 px-5 py-2 text-sm font-semibold text-ink-600 transition-colors hover:bg-accent-600/5"
        >
          Doctor
        </Link>
      </div>
      <p className="mt-2 text-xs text-ink-600">
        Doctors apply in four steps and are verified against their PMDC registration before they
        appear to patients.
      </p>

      <form onSubmit={handleSubmit} className="mt-6 space-y-4">
        <FormError message={error} />

        <Input label="Full name" value={form.full_name} onChange={update('full_name')} required autoComplete="name" />
        <Input label="Email" type="email" value={form.email} onChange={update('email')} required autoComplete="email" />
        <Input
          label="Password"
          type="password"
          value={form.password}
          onChange={update('password')}
          required
          minLength={8}
          autoComplete="new-password"
          hint="At least 8 characters, with letters and numbers."
        />
        <Input label="Phone (optional)" type="tel" value={form.phone} onChange={update('phone')} autoComplete="tel" />

        <div className="grid gap-4 sm:grid-cols-2">
          <Input label="City (optional)" value={form.city} onChange={update('city')} />
          <Input label="Date of birth (optional)" type="date" value={form.date_of_birth} onChange={update('date_of_birth')} />
        </div>
        <Input label="Gender (optional)" value={form.gender} onChange={update('gender')} />

        <Button type="submit" disabled={isSubmitting} className="w-full">
          {isSubmitting ? 'Creating account…' : 'Create account'}
        </Button>
      </form>

      <p className="mt-4 text-sm text-ink-600">
        Already registered?{' '}
        <Link to="/login" className="text-accent-600 underline">
          Log in
        </Link>
      </p>
    </Card>
  )
}
