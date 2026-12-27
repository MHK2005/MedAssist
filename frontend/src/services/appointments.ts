import { request } from '@/services/apiClient'
import type { Appointment, AppointmentStatus, BookingPayload } from '@/types/appointment'

export function bookAppointment(payload: BookingPayload): Promise<Appointment> {
  return request<Appointment>('/appointments', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function listAppointments(status?: string): Promise<Appointment[]> {
  return request<Appointment[]>(`/appointments${status ? `?status=${status}` : ''}`)
}

export function updateStatus(
  id: number,
  status: Exclude<AppointmentStatus, 'pending'>,
): Promise<Appointment> {
  return request<Appointment>(`/appointments/${id}/status`, {
    method: 'PATCH',
    body: JSON.stringify({ status }),
  })
}

export function cancelAppointment(id: number): Promise<Appointment> {
  return request<Appointment>(`/appointments/${id}`, { method: 'DELETE' })
}
