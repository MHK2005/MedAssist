/** Mirrors backend app/schemas/appointment.py */

export type ConsultType = 'in_person' | 'online'
export type AppointmentStatus =
  | 'pending'
  | 'confirmed'
  | 'cancelled'
  | 'completed'
  | 'no_show'

export interface Appointment {
  id: number
  status: AppointmentStatus
  consult_type: ConsultType
  scheduled_start: string
  scheduled_end: string
  reason: string | null
  fee_at_booking: string | null
  diagnosis_session_id: string | null
  reviewed: boolean
  patient_id: number
  patient_name: string
  doctor_id: number
  doctor_name: string
  doctor_specialty: string
  can_join_video: boolean
}

export interface BookingPayload {
  doctor_id: number
  scheduled_start: string
  consult_type: ConsultType
  reason?: string | null
  diagnosis_session_id?: string | null
}

export const STATUS_LABEL: Record<AppointmentStatus, string> = {
  pending: 'Awaiting confirmation',
  confirmed: 'Confirmed',
  cancelled: 'Cancelled',
  completed: 'Completed',
  no_show: 'Missed',
}
