import { openFile, request } from '@/services/apiClient'
import type {
  AppNotification,
  DoctorApplication,
  DoctorMe,
  DocumentKind,
} from '@/types/application'

export const fetchMyApplication = () =>
  request<DoctorApplication>('/doctors/me/verification-status')

export function uploadDocument(kind: DocumentKind, file: File) {
  const form = new FormData()
  form.append('file', file)
  return request<DoctorApplication>(`/doctors/me/documents/${kind}`, {
    method: 'POST',
    body: form,
  })
}

export const viewMyDocument = (kind: DocumentKind) => openFile(`/doctors/me/documents/${kind}`)

export const resubmitApplication = () =>
  request<DoctorApplication>('/doctors/me/application/resubmit', { method: 'POST' })

export const fetchMe = () => request<DoctorMe>('/doctors/me')

export type ProfileChanges = Partial<{
  full_name: string
  phone: string
  license_number: string
  degree: 'MBBS' | 'BDS'
  university: string
  graduation_year: number
  postgraduate_qualifications: string
  additional_certifications: string
  additional_specialties: string
  previous_affiliations: string
  specialty: string
  experience_years: number | null
  bio: string
  consultation_fee: string
  consultation_type: 'online' | 'in_clinic' | 'both'
  city: string
  hospital_name: string
  clinic_address: string
  languages: string
}>

export const updateMyProfile = (changes: ProfileChanges) =>
  request<DoctorMe & { reverification_triggered: boolean; sensitive_fields_changed: string[] }>(
    '/doctors/me',
    { method: 'PUT', body: JSON.stringify(changes) },
  )

export const fetchNotifications = () =>
  request<{ unread: number; items: AppNotification[] }>('/notifications')

export const markNotificationsRead = () =>
  request<{ ok: boolean }>('/notifications/read-all', { method: 'POST' })

export const markNotificationRead = (id: number) =>
  request<{ ok: boolean }>(`/notifications/${id}/read`, { method: 'POST' })

export const fetchReviews = (doctorId: number) =>
  request<{
    average: number | null
    count: number
    items: Array<{ rating: number; comment: string | null; created_at: string; patient: string }>
  }>(`/doctors/${doctorId}/reviews`, { anonymous: true })

export const submitReview = (appointmentId: number, rating: number, comment: string) =>
  request(`/appointments/${appointmentId}/review`, {
    method: 'POST',
    body: JSON.stringify({ rating, comment: comment.trim() || null }),
  })
