import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { Icon } from '@/components/ui/Icon'
import { searchDoctors } from '@/services/doctors'
import type { Assessment } from '@/types/diagnosis'
import { formatFee, specialtyLabel } from '@/utils/format'

const urgencyLabel: Record<number, string> = {
  1: 'Usually settles on its own',
  2: 'Worth seeing a doctor',
  3: 'See a doctor soon',
}

/** Real, verified doctors for the top suggested specialty: their actual fees and consultation types. */
function SuggestedDoctors({ specialty, sessionId }: { specialty: string; sessionId: string }) {
  const { data } = useQuery({
    queryKey: ['suggested-doctors', specialty],
    queryFn: () => searchDoctors({ specialty, page: 1 }),
  })
  if (!data) return null
  return (
    <Card>
      <h2 className="text-lg font-medium">Verified {specialtyLabel(specialty)} doctors</h2>
      {data.items.length === 0 ? (
        <p className="mt-2 text-sm text-ink-600">
          No verified {specialtyLabel(specialty).toLowerCase()} doctor is available yet. You can browse every verified doctor instead.
        </p>
      ) : (
        <ul className="mt-3 space-y-2">
          {data.items.slice(0, 3).map((d) => (
            <li key={d.id}>
              <Link
                to={`/doctors/${d.id}?session=${sessionId}`}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-accent-600/5 px-4 py-3 text-sm hover:bg-accent-600/10"
              >
                <span>
                  <strong>{d.full_name}</strong>
                  <span className="block text-xs text-ink-600">
                    {[d.offers_online && 'Online', d.offers_in_person && 'In person'].filter(Boolean).join(' · ') || 'No hours published'}
                  </span>
                </span>
                <span className="font-semibold">{formatFee(d.consultation_fee)}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}

export function ResultPanel({
  assessment,
  onRestart,
}: {
  assessment: Assessment
  onRestart: () => void
}) {
  const topSpecialty = assessment.conditions.find((c) => c.specialty)?.specialty

  return (
    <div className="space-y-4">
      {assessment.knowledge_base === 'demo' && (
        <p className="glass flex items-start gap-2 rounded-2xl border-alert-600/40 px-4 py-3 text-sm text-alert-600">
          <Icon name="alert" className="mt-0.5 size-4 shrink-0" />
          <span>
          Placeholder knowledge base. These results come from a small hand-written demo set, not
          from a trained model. No accuracy claim can be made from them.
          </span>
        </p>
      )}

      <Card>
        <h2 className="text-xl font-semibold">Preliminary assessment</h2>
        <p className="mt-1 text-sm text-ink-600">
          Based on the information provided. This is not a diagnosis.
        </p>

        {assessment.engine_type === 'ml' && (
          <p className="mt-3 text-xs text-ink-600">
            Probabilities are relative to the conditions the model knows about. They are not the
            chance that you have a condition.
          </p>
        )}

        {assessment.collected_evidence_labels.length > 0 && (
          <div className="mt-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-ink-600">Symptoms considered</p>
            <ul className="mt-2 flex flex-wrap gap-2">
              {assessment.collected_evidence_labels.map((label) => (
                <li key={label} className="rounded-full border border-ink-300 bg-accent-600/5 px-3 py-1 text-xs font-medium">
                  {label}
                </li>
              ))}
            </ul>
          </div>
        )}

        <ol className="mt-5 space-y-3">
          {assessment.conditions.map((condition, index) => (
            <li key={condition.condition_code} className="rounded-2xl border border-ink-300 bg-accent-600/5 p-4">
              <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                <h3 className="font-semibold">
                  Possible condition {index + 1}: {condition.condition_name}
                </h3>
                <span className="shrink-0 text-sm font-semibold">
                  {Math.round(condition.score * 100)}%{' '}
                  <span className="font-normal text-ink-600">
                    {assessment.engine_type === 'ml' ? 'model probability' : 'symptom match'}
                  </span>
                </span>
              </div>
              <div
                className="mt-3 h-2 overflow-hidden rounded-full bg-accent-600/10"
                role="progressbar"
                aria-valuenow={Math.round(condition.score * 100)}
                aria-valuemin={0}
                aria-valuemax={100}
              >
                <div className="grad-bg h-full rounded-full" style={{ width: `${Math.round(condition.score * 100)}%` }} />
              </div>
              <p className="mt-3 text-sm text-ink-600">{condition.rationale}</p>
              {urgencyLabel[condition.urgency_level] && (
                <p className="mt-2 inline-block rounded-full bg-accent-600/10 px-3 py-1 text-xs font-medium">
                  {urgencyLabel[condition.urgency_level]}
                </p>
              )}
            </li>
          ))}
        </ol>

        {assessment.conditions.length === 0 && (
          <p className="mt-4 text-sm text-ink-600">
            Nothing in the knowledge base matched closely enough to list.
          </p>
        )}
      </Card>

      <Card>
        <h2 className="text-lg font-medium">What to do next</h2>
        <p className="mt-2 text-sm text-ink-600">{assessment.general_advice}</p>
      </Card>

      <Card className="border-alert-600/30">
        <h2 className="text-lg font-medium">When to seek urgent care</h2>
        <p className="mt-2 text-sm text-ink-600">
          Stop waiting and get medical help straight away if you develop any of these:
        </p>
        <ul className="mt-2 list-inside list-disc text-sm text-ink-600">
          {assessment.warning_signs.map((sign) => (
            <li key={sign}>{sign}</li>
          ))}
        </ul>
      </Card>

      {topSpecialty && <SuggestedDoctors specialty={topSpecialty} sessionId={assessment.session_id} />}

      <div className="flex flex-wrap gap-3">
        <Link
          to={
            topSpecialty
              ? `/find-doctors?specialty=${topSpecialty}&session=${assessment.session_id}`
              : `/find-doctors?session=${assessment.session_id}`
          }
        >
          <Button>Consult a doctor</Button>
        </Link>
        <Button variant="secondary" onClick={onRestart}>
          Start a new assessment
        </Button>
      </div>

      <p className="glass flex items-start gap-2 rounded-2xl px-4 py-3 text-xs text-ink-600">
        <Icon name="info" className="mt-0.5 size-4 shrink-0" />
        <span>{assessment.disclaimer} Engine: {assessment.engine_type}, model:{' '}
        {assessment.model_version}, knowledge base: {assessment.knowledge_base}.</span>
      </p>
    </div>
  )
}
