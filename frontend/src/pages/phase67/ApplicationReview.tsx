import { useRef, useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { Button } from '@/components/ui/Button'
import { FormError } from '@/components/ui/FormError'
import { Icon } from '@/components/ui/Icon'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { ApiError } from '@/services/apiClient'
import {
  adminAction,
  fetchAdminDoctor,
  recordPmdcCheck,
  viewDoctorDocument,
  type AdminAction,
  type PmdcCheckInput,
} from '@/services/phase67'
import {
  DOCUMENT_LABELS,
  STATUS_LABELS,
  type ApplicationStatus,
  type PmdcCheck,
  type PmdcRegistrationStatus,
} from '@/types/application'
import type { AdminDoctorDetail } from '@/types/phase67'
import { cn } from '@/utils/cn'
import { specialtyLabel } from '@/utils/format'

const when = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString(undefined, { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '—'

const RESULT_TONE = {
  passed: 'bg-emerald-50 text-emerald-800 ring-emerald-300',
  failed: 'bg-red-50 text-red-800 ring-red-300',
  inconclusive: 'bg-amber-50 text-amber-900 ring-amber-300',
}

function Section({ title, children, id }: { title: string; children: React.ReactNode; id?: string }) {
  return (
    <section id={id} className="rounded-2xl border border-slate-200 p-4 md:p-5">
      <h3 className="text-base font-bold">{title}</h3>
      <div className="mt-3">{children}</div>
    </section>
  )
}

function Match({ ok }: { ok: boolean | null }) {
  if (ok === null) return <span className="text-xs text-ink-600">not checked</span>
  return ok ? (
    <span className="inline-flex items-center gap-1 text-xs font-bold text-emerald-700"><Icon name="check" className="size-4" /> matches</span>
  ) : (
    <span className="inline-flex items-center gap-1 text-xs font-bold text-red-700"><Icon name="alert" className="size-4" /> does not match</span>
  )
}

export function ApplicationReview({ id, onClose }: { id: number; onClose: () => void }) {
  const queryClient = useQueryClient()
  const { data: d, isLoading, isError } = useQuery({
    queryKey: ['admin', 'doctor', id],
    queryFn: () => fetchAdminDoctor(id),
  })
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState<'reject' | 'request-info' | 'suspend' | null>(null)
  const [reason, setReason] = useState('')
  const checkForm = useRef<HTMLDivElement>(null)

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ['admin'] })
  }

  const act = useMutation({
    mutationFn: ({ action, why }: { action: AdminAction; why?: string }) => adminAction(id, action, why),
    onSuccess: () => { setError(null); setPending(null); setReason(''); refresh() },
    onError: (e) => {
      if (e instanceof ApiError) {
        setError(e.message)
      } else setError('Could not complete that action.')
    },
  })

  if (isLoading) return <div className="paper p-6 text-sm">Loading application…</div>
  if (isError || !d) return <div className="paper p-6 text-sm text-alert-600">Could not load this application.</div>

  const status = d.status
  const check = d.latest_check
  const canStart = status === 'pending'
  const canApprove = status === 'under_review' || status === 'verified'
  const canSuspend = status === 'active' || status === 'under_review' || status === 'verified' || status === 'expired'
  const canReject = d.allowed_next.includes('rejected')
  const canAsk = d.allowed_next.includes('info_required')
  const blockers = d.approval_blockers
  const isSpecialist = d.specialty !== 'general_medicine'

  return (
    <article className="paper space-y-5 p-4 md:p-7" aria-label={`Application of ${d.full_name}`}>
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-accent-600">Doctor application · {d.public_id}</p>
          <h2 className="mt-1 text-2xl font-bold">{d.full_name}</h2>
          <p className="mt-1 text-sm text-ink-600">
            {d.email} {d.email_verified ? '(verified)' : '(email not verified)'} · {d.phone ?? 'no phone'}
            {' '}{d.phone_verified ? '(verified)' : ''}
          </p>
          <p className="text-xs text-ink-600">Submitted {when(d.submitted_at)}</p>
        </div>
        <div className="flex items-center gap-3">
          <StatusBadge status={status} />
          <Button variant="secondary" onClick={onClose}><Icon name="x" className="size-4" /> Close</Button>
        </div>
      </header>

      {d.reverify_reason && (
        <p role="note" className="rounded-xl bg-orange-50 p-3 text-sm font-medium text-orange-900">
          Reverification required. {d.reverify_reason}
        </p>
      )}
      {d.rejection_reason && (status === 'rejected' || status === 'suspended' || status === 'info_required') && (
        <p role="note" className="rounded-xl bg-red-50 p-3 text-sm text-red-900">
          <strong>Reason on record:</strong> {d.rejection_reason}
        </p>
      )}

      <Section title="Submitted information against the PMDC record">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[34rem] text-left text-sm">
            <thead className="text-xs text-ink-600">
              <tr><th className="py-1.5 pr-3 font-medium">Item</th><th className="py-1.5 pr-3 font-medium">Applicant submitted</th><th className="py-1.5 pr-3 font-medium">PMDC record (as entered by admin)</th><th className="py-1.5 font-medium" /></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              <tr>
                <td className="py-2 pr-3 text-ink-600">Name</td><td className="pr-3 font-medium">{d.full_name}</td>
                <td className="pr-3">{check?.official_name ?? '—'}</td>
                <td><Match ok={check?.official_name ? check.name_match : null} /></td>
              </tr>
              <tr>
                <td className="py-2 pr-3 text-ink-600">PMDC number</td><td className="pr-3 font-mono font-medium">{d.license_number}</td>
                <td className="pr-3">{check ? STATUS_TEXT[check.registration_status] : '—'}</td>
                <td><Match ok={check ? check.registration_status === 'valid' : null} /></td>
              </tr>
              <tr>
                <td className="py-2 pr-3 text-ink-600">Qualification</td>
                <td className="pr-3 font-medium">{[d.degree, d.postgraduate_qualifications].filter(Boolean).join(', ') || '—'}</td>
                <td className="pr-3">{check?.official_qualifications ?? '—'}</td>
                <td><Match ok={check ? check.qualifications_confirmed : null} /></td>
              </tr>
              <tr>
                <td className="py-2 pr-3 text-ink-600">Specialty</td><td className="pr-3 font-medium">{specialtyLabel(d.specialty)}</td>
                <td className="pr-3">{isSpecialist ? 'Specialist qualification must be confirmed' : 'General physician (MBBS)'}</td>
                <td><Match ok={check ? check.specialty_confirmed : null} /></td>
              </tr>
              <tr>
                <td className="py-2 pr-3 text-ink-600">Institution</td><td className="pr-3 font-medium">{d.university}, {d.graduation_year}</td>
                <td className="pr-3">—</td><td />
              </tr>
              <tr>
                <td className="py-2 pr-3 text-ink-600">CNIC</td><td className="pr-3 font-mono font-medium">{d.cnic ?? `ending ${d.cnic_last4}`}</td>
                <td className="pr-3">Compare with the card images below</td>
                <td><Match ok={check ? check.identity_reviewed : null} /></td>
              </tr>
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-xs text-ink-600">
          Practice: {d.consultation_type ?? 'not set'}, fee {d.consultation_fee ? `PKR ${Number(d.consultation_fee).toLocaleString()}` : 'not set'},
          {' '}{[d.hospital_name, d.clinic_address, d.city].filter(Boolean).join(', ') || 'no clinic'} · Experience {d.experience_years ?? '—'} yrs
        </p>
      </Section>

      <Section title="Documents">
        <ul className="grid gap-2 sm:grid-cols-2">
          {d.required_documents.concat(['experience_certificate']).map((kind) => {
            const doc = d.documents.find((x) => x.kind === kind)
            return (
              <li key={kind} className="flex items-center justify-between gap-3 rounded-xl bg-slate-50 px-3 py-2.5 text-sm">
                <span className="min-w-0">
                  <span className="block font-medium">{DOCUMENT_LABELS[kind]}</span>
                  <span className={cn('text-xs', doc ? 'text-emerald-700' : kind === 'experience_certificate' ? 'text-ink-600' : 'font-semibold text-red-700')}>
                    {doc ? doc.filename : kind === 'experience_certificate' ? 'Not provided' : 'Missing'}
                  </span>
                </span>
                {doc && <Button variant="secondary" onClick={() => void viewDoctorDocument(d.id, kind)}>Open</Button>}
              </li>
            )
          })}
        </ul>
        <p className="mt-2 text-xs text-ink-600">Opening a document is logged. An uploaded certificate alone is never proof; verify it on the PMDC register.</p>
      </Section>

      <div ref={checkForm}>
        <Section id="pmdc" title="PMDC verification">
          <p className="text-sm text-ink-600">
            PMDC offers no public API for third parties, and MedAssist does not scrape its site. Look this
            registration up yourself on the official register, then record exactly what you found. The result
            is computed from your entries: anything incomplete is inconclusive and cannot lead to approval.
          </p>
          <a href={d.pmdc_website} target="_blank" rel="noopener noreferrer"
            className="mt-3 inline-flex min-h-11 items-center gap-2 rounded-xl border border-indigo-300 bg-indigo-50 px-4 text-sm font-semibold text-indigo-800 hover:bg-indigo-100">
            <Icon name="search" className="size-4" /> Open the official PMDC website (look up {d.license_number})
          </a>

          {check && <CheckCard check={check} title="Latest check" />}

          <CheckForm key={d.checks.length} d={d} onSaved={refresh} />

          {d.checks.length > 1 && (
            <details className="mt-4 text-sm">
              <summary className="cursor-pointer font-semibold">Earlier checks ({d.checks.length - 1})</summary>
              <div className="mt-2 space-y-2">
                {d.checks.slice(1).map((c) => <CheckCard key={c.id} check={c} title={when(c.checked_at)} />)}
              </div>
            </details>
          )}
        </Section>
      </div>

      <Section title="Decision">
        {blockers.length > 0 && (canApprove || status === 'pending') && (
          <div className="mb-3 rounded-xl bg-amber-50 p-3 text-sm text-amber-900">
            <p className="font-semibold">Cannot approve yet</p>
            <ul className="mt-1 list-disc pl-5">{blockers.map((b) => <li key={b}>{b}</li>)}</ul>
          </div>
        )}
        <div className="flex flex-wrap gap-3">
          {canStart && (
            <Button disabled={act.isPending || !d.documents_complete} onClick={() => act.mutate({ action: 'start-review' })}>Start review</Button>
          )}
          {canApprove && (
            <Button disabled={act.isPending || blockers.length > 0} onClick={() => act.mutate({ action: 'approve' })}>
              <Icon name="verified" className="size-4" /> Approve and make live
            </Button>
          )}
          {status === 'active' && (
            <Button variant="secondary" onClick={() => checkForm.current?.scrollIntoView({ behavior: 'smooth' })}>
              <Icon name="refresh" className="size-4" /> Recheck credentials
            </Button>
          )}
          {canAsk && <Button variant="secondary" onClick={() => setPending('request-info')}>Request information</Button>}
          {canReject && <Button variant="secondary" onClick={() => setPending('reject')}>Reject…</Button>}
          {canSuspend && <Button variant="secondary" onClick={() => setPending('suspend')}><Icon name="ban" className="size-4" /> Suspend…</Button>}
          {status === 'suspended' && <Button variant="secondary" disabled={act.isPending} onClick={() => act.mutate({ action: 'start-review' })}>Reopen for review</Button>}
          {(status === 'expired' || status === 'info_required') && (
            <Button variant="secondary" disabled={act.isPending || !d.documents_complete} onClick={() => act.mutate({ action: 'start-review' })}>Move to review</Button>
          )}
        </div>
        {!d.documents_complete && canStart && (
          <p className="mt-2 text-xs text-ink-600">Review cannot start until every required document is uploaded.</p>
        )}

        {pending && (
          <form className="mt-4 space-y-3" onSubmit={(e: FormEvent) => { e.preventDefault(); act.mutate({ action: pending, why: reason }) }}>
            <label className="block text-sm font-semibold">
              {pending === 'request-info' ? 'What do you need from the doctor?' : pending === 'reject' ? 'Reason for rejection' : 'Reason for suspension'}
              <textarea required minLength={5} maxLength={1000} className="field mt-1 min-h-24 font-normal" value={reason}
                onChange={(e) => setReason(e.target.value)} />
            </label>
            <p className="text-xs text-ink-600">The doctor can read this reason. It is also written to the audit log with your admin ID.</p>
            <div className="flex gap-3">
              <Button type="submit" disabled={act.isPending || reason.trim().length < 5}>Confirm</Button>
              <Button type="button" variant="secondary" onClick={() => { setPending(null); setReason('') }}>Cancel</Button>
            </div>
          </form>
        )}
        <div className="mt-3"><FormError message={error} /></div>
      </Section>

      <Section title="Audit log">
        {d.audit.length === 0 ? <p className="text-sm text-ink-600">Nothing recorded.</p> : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[36rem] text-left text-xs">
              <thead className="text-ink-600"><tr>
                <th className="py-1.5 pr-3 font-medium">When</th><th className="pr-3 font-medium">By</th><th className="pr-3 font-medium">Action</th>
                <th className="pr-3 font-medium">Status change</th><th className="font-medium">Reason</th></tr></thead>
              <tbody className="divide-y divide-slate-100">
                {d.audit.map((a, i) => (
                  <tr key={i}>
                    <td className="py-1.5 pr-3 whitespace-nowrap">{when(a.at)}</td>
                    <td className="pr-3">{a.actor === 'admin' ? `Admin #${a.admin_id}${a.admin_name ? ` (${a.admin_name})` : ''}` : a.actor}</td>
                    <td className="pr-3">{a.action.replace(/_/g, ' ')}</td>
                    <td className="pr-3 whitespace-nowrap">
                      {a.previous_status ? STATUS_LABELS[a.previous_status as ApplicationStatus] ?? a.previous_status : '—'} → {a.new_status ? STATUS_LABELS[a.new_status as ApplicationStatus] ?? a.new_status : '—'}
                    </td>
                    <td>{a.reason ?? ''}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>
    </article>
  )
}

const STATUS_TEXT: Record<PmdcRegistrationStatus, string> = {
  valid: 'Registration valid',
  expired: 'Registration expired',
  suspended: 'Registration suspended',
  invalid: 'Number not found',
  not_checked: 'Not checked',
}

function CheckCard({ check, title }: { check: PmdcCheck; title: string }) {
  return (
    <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="font-semibold">{title}</p>
        <span className={cn('rounded-full px-3 py-0.5 text-xs font-bold capitalize ring-1', RESULT_TONE[check.result])}>{check.result}</span>
      </div>
      <p className="mt-1 text-xs text-ink-600">
        {STATUS_TEXT[check.registration_status]}{check.valid_until ? `, valid until ${check.valid_until}` : ''} · checked {when(check.checked_at)} by admin #{check.checked_by_id}
      </p>
      {check.problems && <p className="mt-1 text-red-800">{check.problems}</p>}
      {(check.evidence_reference || check.evidence_note) && (
        <p className="mt-1 text-xs"><strong>Evidence:</strong> {[check.evidence_reference, check.evidence_note].filter(Boolean).join(' · ')}</p>
      )}
    </div>
  )
}

function CheckForm({ d, onSaved }: { d: AdminDoctorDetail; onSaved: () => void }) {
  const gp = d.specialty === 'general_medicine'
  const [f, setF] = useState({
    registration_status: 'valid' as PmdcRegistrationStatus,
    official_name: '', official_qualifications: '', valid_until: '',
    qualifications_confirmed: false, specialty_confirmed: false, identity_reviewed: false,
    evidence_reference: '', evidence_note: '',
  })
  const [error, setError] = useState<string | null>(null)
  const save = useMutation({
    mutationFn: () => {
      const input: PmdcCheckInput = {
        ...f,
        official_name: f.official_name.trim() || null,
        official_qualifications: f.official_qualifications.trim() || null,
        valid_until: f.valid_until || null,
        evidence_reference: f.evidence_reference.trim() || null,
        evidence_note: f.evidence_note.trim() || null,
      }
      return recordPmdcCheck(d.id, input)
    },
    onSuccess: () => { setError(null); onSaved() },
    onError: (e) => setError(e instanceof ApiError ? e.message : 'Could not record the check.'),
  })
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF((c) => ({ ...c, [k]: e.target.value }))
  const tick = (k: 'qualifications_confirmed' | 'specialty_confirmed' | 'identity_reviewed') => (e: { target: { checked: boolean } }) =>
    setF((c) => ({ ...c, [k]: e.target.checked }))
  const live = d.status === 'active'

  return (
    <form className="mt-5 space-y-4" onSubmit={(e: FormEvent) => { e.preventDefault(); save.mutate() }}>
      <h4 className="font-semibold">{live ? 'Record a recheck' : 'Record what the PMDC register shows'}</h4>
      {live && <p className="text-xs text-ink-600">A recheck that does not pass takes this doctor offline until it is resolved.</p>}
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="block text-sm font-semibold">Registration status on PMDC
          <select className="field mt-1 font-normal" value={f.registration_status} onChange={set('registration_status')}>
            {(Object.keys(STATUS_TEXT) as PmdcRegistrationStatus[]).map((k) => <option key={k} value={k}>{STATUS_TEXT[k]}</option>)}
          </select>
        </label>
        <label className="block text-sm font-semibold">Name as shown on PMDC
          <input className="field mt-1 font-normal" value={f.official_name} onChange={set('official_name')} />
        </label>
        <label className="block text-sm font-semibold">Qualifications as shown on PMDC
          <input className="field mt-1 font-normal" value={f.official_qualifications} onChange={set('official_qualifications')} />
        </label>
        <label className="block text-sm font-semibold">Registration valid until (if shown)
          <input type="date" className="field mt-1 font-normal" value={f.valid_until} onChange={set('valid_until')} />
        </label>
      </div>
      <div className="space-y-1 text-sm">
        <label className="flex min-h-11 cursor-pointer items-center gap-3"><input type="checkbox" className="size-5 accent-indigo-600" checked={f.qualifications_confirmed} onChange={tick('qualifications_confirmed')} /> The qualifications match the PMDC record</label>
        {!gp && <label className="flex min-h-11 cursor-pointer items-center gap-3"><input type="checkbox" className="size-5 accent-indigo-600" checked={f.specialty_confirmed} onChange={tick('specialty_confirmed')} /> The specialist qualification supports the claimed specialty</label>}
        <label className="flex min-h-11 cursor-pointer items-center gap-3"><input type="checkbox" className="size-5 accent-indigo-600" checked={f.identity_reviewed} onChange={tick('identity_reviewed')} /> I reviewed the CNIC and photograph against the applicant</label>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="block text-sm font-semibold">Evidence reference
          <input className="field mt-1 font-normal" value={f.evidence_reference} placeholder="Where you checked, date, reference" onChange={set('evidence_reference')} />
        </label>
        <label className="block text-sm font-semibold">Notes
          <input className="field mt-1 font-normal" value={f.evidence_note} onChange={set('evidence_note')} />
        </label>
      </div>
      <FormError message={error} />
      <Button type="submit" disabled={save.isPending}>{save.isPending ? 'Recording…' : 'Record PMDC check'}</Button>
    </form>
  )
}
