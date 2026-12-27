import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'

import { AppointmentCard } from '@/components/appointments/AppointmentCard'
import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { listAppointments, updateStatus } from '@/services/appointments'
import type { Appointment } from '@/types/appointment'

export function DoctorAppointments() {
  const queryClient = useQueryClient()

  const { data, isLoading, isError } = useQuery({
    queryKey: ['appointments'],
    queryFn: () => listAppointments(),
  })

  const change = useMutation({
    mutationFn: ({ id, status }: { id: number; status: 'confirmed' | 'cancelled' | 'completed' | 'no_show' }) =>
      updateStatus(id, status),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['appointments'] }),
  })

  /** Which buttons make sense depends on where the appointment is in its
   *  lifecycle. The API enforces the same transitions, so a stale page
   *  gets a 409 rather than a wrong state. */
  function contextLinks(appointment: Appointment) {
    return (
      <>
        {appointment.diagnosis_session_id && (
          <Link to={`/doctor/appointments/${appointment.id}/assessment`}>
            <Button variant="secondary">View assessment</Button>
          </Link>
        )}
        {appointment.status !== 'cancelled' && (
          <Link
            to={`/doctor/patients/${appointment.patient_id}/records?name=${encodeURIComponent(appointment.patient_name)}`}
          >
            <Button variant="secondary">Patient records</Button>
          </Link>
        )}
      </>
    )
  }

  function actionsFor(appointment: Appointment) {
    const busy = change.isPending
    if (appointment.status === 'pending') {
      return (
        <>
          {contextLinks(appointment)}
          <Button
            disabled={busy}
            onClick={() => change.mutate({ id: appointment.id, status: 'confirmed' })}
          >
            Accept
          </Button>
          <Button
            variant="secondary"
            disabled={busy}
            onClick={() => change.mutate({ id: appointment.id, status: 'cancelled' })}
          >
            Decline
          </Button>
        </>
      )
    }
    if (appointment.status === 'confirmed') {
      return (
        <>
          {contextLinks(appointment)}
          <Button
            disabled={busy}
            onClick={() => change.mutate({ id: appointment.id, status: 'completed' })}
          >
            Mark completed
          </Button>
          <Button
            variant="secondary"
            disabled={busy}
            onClick={() => change.mutate({ id: appointment.id, status: 'no_show' })}
          >
            Patient did not attend
          </Button>
        </>
      )
    }
    return contextLinks(appointment)
  }

  const pending = data?.filter((appointment) => appointment.status === 'pending') ?? []
  const rest = data?.filter((appointment) => appointment.status !== 'pending') ?? []

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Appointments</h1>
        <p className="mt-1 text-sm text-ink-600">
          {pending.length} request{pending.length === 1 ? '' : 's'} waiting for you.
        </p>
      </div>

      {isLoading && <p className="text-sm text-ink-600">Loading…</p>}
      {isError && <p className="text-sm text-alert-600">Could not load appointments.</p>}

      {pending.length > 0 && (
        <section className="space-y-4">
          <h2 className="text-lg font-medium">Requests</h2>
          <div className="grid gap-4 lg:grid-cols-2">
            {pending.map((appointment) => (
              <AppointmentCard
                key={appointment.id}
                appointment={appointment}
                viewAs="doctor"
                actions={actionsFor(appointment)}
              />
            ))}
          </div>
        </section>
      )}

      <section className="space-y-4">
        <h2 className="text-lg font-medium">Everything else</h2>
        {rest.length === 0 && (
          <Card>
            <p className="text-sm text-ink-600">Nothing here yet.</p>
          </Card>
        )}
        <div className="grid gap-4 lg:grid-cols-2">
          {rest.map((appointment) => (
            <AppointmentCard
              key={appointment.id}
              appointment={appointment}
              viewAs="doctor"
              actions={actionsFor(appointment)}
            />
          ))}
        </div>
      </section>
    </div>
  )
}
