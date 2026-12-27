import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { MessageBubble } from '@/components/diagnosis/MessageBubble'
import { fetchLinkedAssessment } from '@/services/phase67'
import { formatDateTime } from '@/utils/format'

/**
 * The AI assessment a patient completed before booking, shown to their
 * doctor. This is where the diagnosis feature feeds into care: the doctor
 * opens the consultation already knowing what the patient reported.
 */
export function AppointmentAssessment() {
  const { appointmentId } = useParams()
  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['linked-assessment', appointmentId],
    queryFn: () => fetchLinkedAssessment(Number(appointmentId)),
  })

  if (isLoading) return <p className="text-sm text-ink-600">Loading…</p>
  if (isError || !data) {
    return (
      <Card className="max-w-xl">
        <p className="text-sm text-alert-600">
          {error instanceof Error ? error.message : 'Could not load the assessment.'}
        </p>
      </Card>
    )
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Patient's pre-visit assessment</h1>
          <p className="mt-1 text-sm text-ink-600">Completed {formatDateTime(data.started_at)}</p>
        </div>
        <Link to="/doctor/appointments">
          <Button variant="secondary">Back to appointments</Button>
        </Link>
      </div>

      {data.emergency_flagged && (
        <p role="alert" className="rounded border-2 border-alert-600 bg-alert-600/5 px-4 py-3 text-sm text-alert-600">
          The patient reported a red-flag symptom during this assessment and was advised to seek
          urgent care.
        </p>
      )}

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <Card>
          <h2 className="mb-3 text-lg font-medium">Transcript</h2>
          <div className="space-y-3">
            {data.transcript
              .filter((m) => m.role === 'user' || m.role === 'assistant')
              .map((message, index) => (
                <MessageBubble
                  key={index}
                  role={message.role as 'user' | 'assistant'}
                  content={message.content}
                />
              ))}
          </div>
        </Card>

        <div className="space-y-4">
          <Card>
            <h2 className="text-sm font-medium">Reported</h2>
            <p className="mt-2 text-sm text-ink-600">
              {data.collected.length ? data.collected.join(', ') : 'Nothing recognised.'}
            </p>
          </Card>

          <Card>
            <h2 className="text-sm font-medium">System's preliminary ranking</h2>
            {data.conditions.length === 0 && (
              <p className="mt-2 text-sm text-ink-600">No ranking was produced.</p>
            )}
            <ol className="mt-2 space-y-2 text-sm">
              {data.conditions.map((c) => (
                <li key={c.name}>
                  <span className="font-medium">{c.name}</span>{' '}
                  <span className="text-ink-600">({Math.round(c.score * 100)}%)</span>
                </li>
              ))}
            </ol>
            <p className="mt-3 text-xs text-ink-600">
              Engine {data.engine_type ?? 'n/a'}, model {data.model_version ?? 'n/a'}, knowledge
              base {data.knowledge_base ?? 'n/a'}. Decision support only, not a diagnosis.
            </p>
          </Card>
        </div>
      </div>
    </div>
  )
}
