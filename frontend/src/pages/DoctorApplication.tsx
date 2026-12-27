import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useLocation } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { FormError } from '@/components/ui/FormError'
import { Icon } from '@/components/ui/Icon'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { useAuth } from '@/hooks/useAuth'
import { ApiError } from '@/services/apiClient'
import { resendVerification } from '@/services/auth'
import {
  fetchMyApplication,
  resubmitApplication,
  uploadDocument,
  viewMyDocument,
} from '@/services/application'
import {
  DOCUMENT_LABELS,
  STATUS_HELP,
  STATUS_LABELS,
  type ApplicationStatus,
  type DocumentKind,
} from '@/types/application'
import { cn } from '@/utils/cn'

const TRACK: Array<{ key: string; label: string; reached: (s: ApplicationStatus) => boolean }> = [
  { key: 'submitted', label: 'Submitted', reached: () => true },
  {
    key: 'review',
    label: 'Under review',
    reached: (s) => ['under_review', 'info_required', 'verified', 'active', 'suspended', 'expired'].includes(s),
  },
  { key: 'verified', label: 'Verified', reached: (s) => s === 'active' || s === 'verified' },
]

const HEADLINE: Record<ApplicationStatus, string> = {
  pending: 'Application submitted',
  under_review: 'Under review',
  info_required: 'We need more information',
  verified: 'Almost there',
  rejected: 'Application not approved',
  active: 'You are verified',
  suspended: 'Account suspended',
  expired: 'Credentials expired: reverification required',
}

function formatWhen(iso: string) {
  return new Date(iso).toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
}

/** The verification status page. Doctors who are not live land here after login,
 *  whatever their situation: pending, more information needed, rejected, suspended or expired. */
export function DoctorApplication() {
  const { user, refreshUser } = useAuth()
  const location = useLocation()
  const queryClient = useQueryClient()
  // The status may have changed since the last login: ask the server who this is now.
  useEffect(() => {
    void refreshUser()
  }, [refreshUser])
  const arrival = location.state as { justSubmitted?: boolean; failedUploads?: number } | null

  const { data, isLoading, isError } = useQuery({ queryKey: ['my-application'], queryFn: fetchMyApplication })
  const [busyKind, setBusyKind] = useState<DocumentKind | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [devLink, setDevLink] = useState<string | null>(null)

  const upload = useMutation({
    mutationFn: ({ kind, file }: { kind: DocumentKind; file: File }) => uploadDocument(kind, file),
    onMutate: ({ kind }) => { setBusyKind(kind); setMessage(null) },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['my-application'] })
      void refreshUser()
    },
    onError: (e) => setMessage(e instanceof ApiError ? e.message : 'Upload failed.'),
    onSettled: () => setBusyKind(null),
  })

  const resubmit = useMutation({
    mutationFn: resubmitApplication,
    onSuccess: () => {
      setMessage('Resubmitted. An administrator will review it again.')
      void queryClient.invalidateQueries({ queryKey: ['my-application'] })
      void refreshUser()
    },
    onError: (e) => setMessage(e instanceof ApiError ? e.message : 'Could not resubmit.'),
  })

  const verifyMail = useMutation({
    mutationFn: resendVerification,
    onSuccess: (r) => {
      setDevLink(r.dev_verification_link)
      setMessage(r.already_verified ? 'Your email is already verified.' : r.email_configured || !r.dev_verification_link ? 'Verification email sent.' : null)
    },
    onError: (e) => setMessage(e instanceof ApiError ? e.message : 'Could not send the email.'),
  })

  if (isLoading) return <p className="text-sm text-ink-600">Loading…</p>
  if (isError || !data) return <p className="text-sm text-alert-600">Could not load your application.</p>

  const status = data.status
  const locked = status === 'suspended'
  const bad = status === 'rejected' || status === 'suspended' || status === 'expired' || status === 'info_required'
  const reason = data.rejection_reason ?? data.reverify_reason

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      {arrival?.justSubmitted && (
        <div role="status" className="rounded-2xl border border-emerald-300/60 bg-emerald-400/15 p-5 text-white">
          <p className="flex items-center gap-2 text-lg font-bold">
            <Icon name="check" className="size-6" /> Application submitted
          </p>
          <p className="mt-1 text-sm">
            Your doctor ID is <strong>{data.public_id}</strong>. We notified the administrators. You are
            not visible to patients until your PMDC registration is verified.
            {arrival.failedUploads ? ` ${arrival.failedUploads} document(s) did not upload. Add them below.` : ''}
          </p>
        </div>
      )}

      <Card>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-accent-600">Verification status</p>
            <h1 className="mt-1 text-2xl font-bold">{HEADLINE[status]}</h1>
          </div>
          <div className="flex items-center gap-2 rounded-xl bg-white p-1">
            <StatusBadge status={status} />
          </div>
        </div>
        <p className="mt-3 text-sm text-ink-600">{STATUS_HELP[status]}</p>
        {data.public_id && <p className="mt-1 text-xs text-ink-600">Doctor ID: <strong>{data.public_id}</strong></p>}

        {bad && reason && (
          <div role="alert" className="mt-4 rounded-xl border border-alert-600/40 bg-red-400/10 p-4 text-sm">
            <p className="font-semibold text-alert-600">
              {status === 'info_required' ? 'What the administrator asked for' : 'Reason'}
            </p>
            <p className="mt-1">{reason}</p>
          </div>
        )}

        <ol className="mt-6 grid grid-cols-3 gap-2" aria-label="Verification progress">
          {TRACK.map((t) => {
            const done = t.reached(status) && !(bad && t.key === 'verified')
            return (
              <li key={t.key} className="text-center">
                <span className={cn('mx-auto flex size-9 items-center justify-center rounded-full border-2 text-sm font-bold',
                  done ? 'grad-bg border-transparent text-white' : 'border-white/30 text-ink-600')}>
                  {done ? <Icon name="check" className="size-5" /> : TRACK.indexOf(t) + 1}
                </span>
                <span className="mt-1 block text-xs font-semibold">{t.label}</span>
              </li>
            )
          })}
        </ol>

        <div className="mt-6 flex flex-wrap gap-3">
          {status === 'active' && (
            <Link to="/doctor/dashboard"><Button>Go to dashboard</Button></Link>
          )}
          {data.can_resubmit && (
            <Button disabled={!data.complete || resubmit.isPending} onClick={() => resubmit.mutate()}>
              {resubmit.isPending ? 'Sending…' : 'Resubmit for review'}
            </Button>
          )}
          <Link to="/doctor/profile"><Button variant="secondary">View my profile</Button></Link>
        </div>
        {data.can_resubmit && !data.complete && (
          <p className="mt-2 text-xs text-ink-600">Upload every required document below first.</p>
        )}
      </Card>

      <FormError message={message} />

      {user && !user.email_verified_at && (
        <Card>
          <h2 className="flex items-center gap-2 text-base font-semibold"><Icon name="info" className="size-5" /> Verify your email</h2>
          <p className="mt-1 text-sm text-ink-600">We sent a link to {user.email}. Verifying it lets us reach you about your application.</p>
          <Button variant="secondary" className="mt-3" disabled={verifyMail.isPending} onClick={() => verifyMail.mutate()}>
            {verifyMail.isPending ? 'Sending…' : 'Send the link again'}
          </Button>
          {devLink && (
            <p className="mt-3 rounded-xl bg-amber-400/15 p-3 text-sm">
              Development mode, no mail server configured:{' '}
              <a className="break-all font-semibold underline" href={devLink}>open the verification link</a>
            </p>
          )}
        </Card>
      )}

      {!locked && (
        <Card>
          <h2 className="text-lg font-semibold">Documents</h2>
          <p className="mt-1 text-sm text-ink-600">
            Stored encrypted. Only you and MedAssist administrators can open them.
          </p>
          <ul className="mt-4 divide-y divide-white/10">
            {data.required_documents.concat(['experience_certificate']).map((kind) => {
              const have = data.documents.find((d) => d.kind === kind)
              const optional = kind === 'experience_certificate'
              return (
                <li key={kind} className="flex flex-wrap items-center justify-between gap-3 py-3">
                  <div className="min-w-0">
                    <p className="text-sm font-semibold">{DOCUMENT_LABELS[kind]}</p>
                    <p className={cn('text-xs', have ? 'text-mint-500' : optional ? 'text-ink-600' : 'text-alert-600')}>
                      {have ? `Uploaded: ${have.filename}` : optional ? 'Optional' : 'Missing, required'}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {have && (
                      <Button variant="secondary" onClick={() => void viewMyDocument(kind)}>View</Button>
                    )}
                    <label className="btn btn-secondary cursor-pointer">
                      {busyKind === kind ? 'Uploading…' : have ? 'Replace' : 'Upload'}
                      <input type="file" className="sr-only" accept="image/png,image/jpeg,application/pdf"
                        disabled={busyKind !== null}
                        onChange={(e) => {
                          const file = e.target.files?.[0]
                          e.target.value = ''
                          if (file) upload.mutate({ kind, file })
                        }} />
                    </label>
                  </div>
                </li>
              )
            })}
          </ul>
        </Card>
      )}

      <Card>
        <h2 className="text-lg font-semibold">History</h2>
        {data.history.length === 0 ? (
          <p className="mt-2 text-sm text-ink-600">Nothing yet.</p>
        ) : (
          <ol className="mt-3 space-y-3">
            {data.history.map((h, i) => (
              <li key={i} className="flex gap-3 text-sm">
                <span className="mt-1.5 size-2.5 shrink-0 rounded-full bg-violet-300" aria-hidden="true" />
                <div>
                  <p className="font-medium">
                    {h.action.replace(/_/g, ' ')}
                    {h.new_status && h.new_status !== h.previous_status && (
                      <span className="text-ink-600"> → {STATUS_LABELS[h.new_status as ApplicationStatus] ?? h.new_status}</span>
                    )}
                  </p>
                  {h.reason && <p className="text-ink-600">{h.reason}</p>}
                  <p className="text-xs text-ink-600">{formatWhen(h.at)} · {h.actor}</p>
                </div>
              </li>
            ))}
          </ol>
        )}
      </Card>
    </div>
  )
}
