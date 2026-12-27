import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'

import { Card } from '@/components/ui/Card'
import { Button } from '@/components/ui/Button'
import { listSessions } from '@/services/diagnosis'

const statusLabel: Record<string, string> = {
  active: 'Not finished',
  completed: 'Completed',
  escalated: 'Urgent care advised',
  abandoned: 'Abandoned',
}

export function DiagnosisHistory() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ['diagnosis', 'sessions'],
    queryFn: listSessions,
  })

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold">Assessment history</h1>
        <p className="mt-1 text-sm text-ink-600">Every assessment you have run, most recent first.</p>
      </div>

      {isLoading && <p className="text-sm text-ink-600">Loading…</p>}
      {isError && <p className="text-sm text-alert-600">Could not load your history.</p>}

      {data?.length === 0 && (
        <Card className="max-w-xl">
          <p className="text-sm text-ink-600">No assessments yet.</p>
          <Link to="/ai-diagnosis">
            <Button className="mt-4">Start one</Button>
          </Link>
        </Card>
      )}

      <ul className="space-y-3">
        {data?.map((session) => (
          <li key={session.session_id}>
            <Card>
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <p className="font-medium">
                  {session.top_condition ?? 'No assessment produced'}
                </p>
                <span
                  className={
                    session.emergency_flagged ? 'text-sm text-alert-600' : 'text-sm text-ink-600'
                  }
                >
                  {statusLabel[session.status] ?? session.status}
                </span>
              </div>
              <p className="mt-1 text-xs text-ink-600">
                {new Date(session.started_at).toLocaleString()}
              </p>
            </Card>
          </li>
        ))}
      </ul>
    </div>
  )
}
