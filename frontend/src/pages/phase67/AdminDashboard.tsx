import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { Icon } from '@/components/ui/Icon'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { ApplicationReview } from '@/pages/phase67/ApplicationReview'
import { fetchAdminDoctors, fetchAdminStats, type AdminFilter } from '@/services/phase67'
import { cn } from '@/utils/cn'
import { specialtyLabel } from '@/utils/format'

const FILTERS: Array<[AdminFilter, string]> = [
  ['needs_review', 'Needs action'],
  ['pending', 'Pending'],
  ['under_review', 'Under review'],
  ['info_required', 'Info required'],
  ['active', 'Verified'],
  ['rejected', 'Rejected'],
  ['suspended', 'Suspended'],
  ['expired', 'Expired credentials'],
  ['all', 'All'],
]

function Stat({ label, value }: { label: string; value: number | string }) {
  return (
    <Card>
      <p className="text-sm text-ink-600">{label}</p>
      <p className="mt-1 text-2xl font-semibold">{value}</p>
    </Card>
  )
}

function Breakdown({ title, data }: { title: string; data: Record<string, number> }) {
  const entries = Object.entries(data)
  return (
    <Card>
      <h2 className="text-sm font-medium">{title}</h2>
      {entries.length === 0 ? (
        <p className="mt-2 text-sm text-ink-600">None yet.</p>
      ) : (
        <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1 text-sm">
          {entries.map(([key, count]) => (
            <div key={key} className="contents">
              <dt className="capitalize text-ink-600">{key.replace(/_/g, ' ')}</dt>
              <dd>{count}</dd>
            </div>
          ))}
        </dl>
      )}
    </Card>
  )
}

export function AdminDashboard() {
  const [filter, setFilter] = useState<AdminFilter>('needs_review')
  const [selected, setSelected] = useState<number | null>(null)

  const stats = useQuery({ queryKey: ['admin', 'stats'], queryFn: fetchAdminStats })
  const doctors = useQuery({
    queryKey: ['admin', 'doctors', filter],
    queryFn: () => fetchAdminDoctors(filter),
  })

  const s = stats.data

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <h1 className="text-2xl font-semibold">Platform overview</h1>

      {s && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="Patients" value={s.patients} />
            <Stat label="Doctors" value={s.doctors} />
            <Stat label="Applications to review" value={s.doctors_pending_verification} />
            <Stat label="Assessments sent to urgent care" value={s.assessments_escalated} />
          </div>
          <div className="grid gap-4 lg:grid-cols-3">
            <Breakdown title="Doctors by status" data={s.doctors_by_status ?? {}} />
            <Breakdown title="Appointments" data={s.appointments_by_status} />
            <Breakdown title="Assessments" data={s.assessments_by_status} />
          </div>
        </>
      )}

      {selected !== null && <ApplicationReview id={selected} onClose={() => setSelected(null)} />}

      <Card>
        <h2 className="text-lg font-medium">Doctor applications</h2>
        <p className="mt-1 text-sm text-ink-600">
          A doctor appears in patient search only when Verified. Approval needs complete documents
          and a passed PMDC check that an administrator recorded.
        </p>
        <div className="mt-4 flex flex-wrap gap-2" role="tablist" aria-label="Filter applications">
          {FILTERS.map(([value, text]) => (
            <button
              key={value}
              type="button"
              role="tab"
              aria-selected={filter === value}
              onClick={() => setFilter(value)}
              className={cn(
                'min-h-10 rounded-full border px-4 text-sm font-semibold transition-colors',
                filter === value ? 'grad-bg border-transparent text-white' : 'border-ink-300 text-ink-600 hover:bg-accent-600/5',
              )}
            >
              {text}
            </button>
          ))}
        </div>

        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[46rem] text-left text-sm">
            <thead className="text-ink-600">
              <tr>
                <th className="py-2 pr-4 font-medium">Doctor</th>
                <th className="py-2 pr-4 font-medium">PMDC number</th>
                <th className="py-2 pr-4 font-medium">Specialty / qualifications</th>
                <th className="py-2 pr-4 font-medium">Submitted</th>
                <th className="py-2 pr-4 font-medium">Status</th>
                <th className="py-2 pr-4 font-medium">Documents</th>
                <th className="py-2 font-medium" />
              </tr>
            </thead>
            <tbody className="divide-y divide-ink-300">
              {doctors.data?.map((d) => (
                <tr key={d.id}>
                  <td className="py-3 pr-4">
                    <span className="font-semibold">{d.full_name}</span>
                    <span className="block text-xs text-ink-600">{d.email}</span>
                    <span className="block text-xs text-ink-600">{d.public_id}</span>
                  </td>
                  <td className="py-3 pr-4 font-mono text-xs">{d.license_number}</td>
                  <td className="py-3 pr-4">
                    {specialtyLabel(d.specialty)}
                    <span className="block text-xs text-ink-600">
                      {[d.degree, d.postgraduate_qualifications].filter(Boolean).join(', ')}
                    </span>
                  </td>
                  <td className="py-3 pr-4 text-xs">
                    {d.submitted_at ? new Date(d.submitted_at).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) : '—'}
                  </td>
                  <td className="py-3 pr-4">
                    <div className="inline-block rounded-full bg-white"><StatusBadge status={d.status} /></div>
                    {d.reverify_reason && <span className="mt-1 block text-xs text-amber-700">Reverification</span>}
                  </td>
                  <td className="py-3 pr-4 text-xs">
                    {d.documents_complete ? (
                      <span className="text-mint-500">Complete</span>
                    ) : (
                      <span className="text-alert-600">{d.missing_documents.length} missing</span>
                    )}
                    {d.latest_check && (
                      <span className="block text-ink-600">PMDC check: {d.latest_check.result}</span>
                    )}
                  </td>
                  <td className="py-3 text-right">
                    <Button variant="secondary" onClick={() => { setSelected(d.id); window.scrollTo({ top: 0, behavior: 'smooth' }) }}>
                      <Icon name="search" className="size-4" /> View
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {doctors.data?.length === 0 && <p className="py-4 text-sm text-ink-600">Nobody in this list.</p>}
        </div>
      </Card>
    </div>
  )
}
