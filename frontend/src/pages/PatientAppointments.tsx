import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import { AppointmentCard } from '@/components/appointments/AppointmentCard'
import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { StarPicker } from '@/components/ui/Stars'
import { ApiError } from '@/services/apiClient'
import { submitReview } from '@/services/application'
import { cancelAppointment, listAppointments } from '@/services/appointments'

function ReviewBox({ appointmentId, onDone }: { appointmentId: number; onDone: () => void }) {
  const [rating, setRating] = useState(0)
  const [comment, setComment] = useState('')
  const [error, setError] = useState<string | null>(null)
  const send = useMutation({
    mutationFn: () => submitReview(appointmentId, rating, comment),
    onSuccess: onDone,
    onError: (e) => setError(e instanceof ApiError ? e.message : 'Could not send your rating.'),
  })
  return (
    <div className="w-full space-y-2 rounded-xl bg-accent-600/5 p-3">
      <p className="text-sm font-semibold">Rate this doctor</p>
      <StarPicker value={rating} onChange={setRating} />
      <textarea className="field min-h-20" maxLength={600} placeholder="Optional comment" value={comment}
        onChange={(e) => setComment(e.target.value)} />
      {error && <p role="alert" className="text-sm text-alert-600">{error}</p>}
      <Button disabled={rating === 0 || send.isPending} onClick={() => send.mutate()}>
        {send.isPending ? 'Sending…' : 'Submit rating'}
      </Button>
    </div>
  )
}

export function PatientAppointments() {
  const queryClient = useQueryClient()

  const { data, isLoading, isError } = useQuery({
    queryKey: ['appointments'],
    queryFn: () => listAppointments(),
  })

  const cancel = useMutation({
    mutationFn: cancelAppointment,
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['appointments'] }),
  })

  const cancellable = new Set(['pending', 'confirmed'])

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold">My appointments</h1>
        <p className="mt-1 text-sm text-ink-600">Most recent first.</p>
      </div>

      {isLoading && <p className="text-sm text-ink-600">Loading…</p>}
      {isError && <p className="text-sm text-alert-600">Could not load your appointments.</p>}

      {data?.length === 0 && (
        <Card className="max-w-xl">
          <p className="text-sm text-ink-600">You have no appointments yet.</p>
          <Link to="/find-doctors">
            <Button className="mt-4">Find a doctor</Button>
          </Link>
        </Card>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        {data?.map((appointment) => (
          <AppointmentCard
            key={appointment.id}
            appointment={appointment}
            viewAs="patient"
            actions={
              cancellable.has(appointment.status) ? (
                <Button
                  variant="secondary"
                  disabled={cancel.isPending}
                  onClick={() => cancel.mutate(appointment.id)}
                >
                  Cancel
                </Button>
              ) : appointment.status === 'completed' && !appointment.reviewed ? (
                <ReviewBox
                  appointmentId={appointment.id}
                  onDone={() => void queryClient.invalidateQueries({ queryKey: ['appointments'] })}
                />
              ) : appointment.status === 'completed' ? (
                <p className="text-sm text-ink-600">Thanks, you rated this appointment.</p>
              ) : null
            }
          />
        ))}
      </div>
    </div>
  )
}
