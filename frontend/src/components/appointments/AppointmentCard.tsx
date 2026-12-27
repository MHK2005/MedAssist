import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import type { Appointment } from '@/types/appointment'
import { STATUS_LABEL } from '@/types/appointment'
import { cn } from '@/utils/cn'
import { formatDateTime, formatFee, specialtyLabel } from '@/utils/format'

interface AppointmentCardProps {
  appointment: Appointment
  /** 'patient' shows the doctor's details, 'doctor' shows the patient's. */
  viewAs: 'patient' | 'doctor'
  actions?: ReactNode
}

const statusTone: Record<string, string> = {
  pending: 'text-ink-600',
  confirmed: 'text-accent-600',
  cancelled: 'text-alert-600',
  completed: 'text-ink-600',
  no_show: 'text-alert-600',
}

export function AppointmentCard({ appointment, viewAs, actions }: AppointmentCardProps) {
  const other =
    viewAs === 'patient'
      ? `${appointment.doctor_name}, ${specialtyLabel(appointment.doctor_specialty)}`
      : appointment.patient_name

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="font-medium">{other}</h3>
        <span className={cn('text-sm', statusTone[appointment.status])}>
          {STATUS_LABEL[appointment.status]}
        </span>
      </div>

      <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-sm">
        <dt className="text-ink-600">When</dt>
        <dd>{formatDateTime(appointment.scheduled_start)}</dd>
        <dt className="text-ink-600">Type</dt>
        <dd>{appointment.consult_type === 'online' ? 'Online' : 'In person'}</dd>
        {viewAs === 'patient' && (
          <>
            <dt className="text-ink-600">Fee</dt>
            <dd>{formatFee(appointment.fee_at_booking)}</dd>
          </>
        )}
      </dl>

      {appointment.reason && (
        <p className="text-sm text-ink-600">Reason given: {appointment.reason}</p>
      )}

      {appointment.diagnosis_session_id && (
        <p className="text-xs text-ink-600">
          Booked after an AI symptom assessment. The transcript is attached to this appointment.
        </p>
      )}

      {appointment.can_join_video && (
        <Link to={`/${viewAs}/consultation/${appointment.id}`}>
          <Button>Join video call</Button>
        </Link>
      )}

      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </Card>
  )
}
