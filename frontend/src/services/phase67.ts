import { downloadFile, openFile, request } from '@/services/apiClient'
import type { ApplicationStatus, DocumentKind, PmdcRegistrationStatus } from '@/types/application'
import type {
  AdminDoctor,
  AdminDoctorDetail,
  AdminStats,
  LinkedAssessment,
  MedicalRecord,
  RecordType,
  Room,
} from '@/types/phase67'

// ---- video consultation
export const openRoom = (appointmentId: number) =>
  request<Room>(`/consultations/${appointmentId}/room`, { method: 'POST' })

export const endConsultation = (appointmentId: number, doctorNotes?: string) =>
  request(`/consultations/${appointmentId}/end`, {
    method: 'POST',
    body: JSON.stringify({ doctor_notes: doctorNotes ?? null }),
  })

export const fetchLinkedAssessment = (appointmentId: number) =>
  request<LinkedAssessment>(`/appointments/${appointmentId}/assessment`)

// ---- medical records
export function uploadRecord(title: string, recordType: RecordType, file: File) {
  const form = new FormData()
  form.append('title', title)
  form.append('record_type', recordType)
  form.append('file', file)
  return request<MedicalRecord>('/records', { method: 'POST', body: form })
}

export const listMyRecords = () => request<MedicalRecord[]>('/records')

export const listPatientRecords = (patientId: number) =>
  request<MedicalRecord[]>(`/records/patient/${patientId}`)

export const downloadRecord = (record: MedicalRecord) =>
  downloadFile(`/records/${record.id}/download`, record.original_filename)

export const deleteRecord = (id: number) => request<void>(`/records/${id}`, { method: 'DELETE' })

// ---- admin
export const fetchAdminStats = () => request<AdminStats>('/admin/stats')

export type AdminFilter = 'needs_review' | ApplicationStatus | 'all'

export const fetchAdminDoctors = (status: AdminFilter) =>
  request<AdminDoctor[]>(`/admin/doctors?status=${status}`)

export const fetchAdminDoctor = (id: number) =>
  request<AdminDoctorDetail>(`/admin/doctors/${id}`)

export const setApplicationStatus = (id: number, status: ApplicationStatus, reason?: string) =>
  request(`/admin/doctors/${id}/status`, {
    method: 'PATCH',
    body: JSON.stringify({ status, reason: reason ?? null }),
  })

export type AdminAction = 'start-review' | 'approve' | 'reject' | 'request-info' | 'suspend'

export const adminAction = (id: number, action: AdminAction, reason?: string) =>
  request(`/admin/doctors/${id}/${action}`, {
    method: 'POST',
    body: reason === undefined ? undefined : JSON.stringify({ reason }),
  })

export interface PmdcCheckInput {
  registration_status: PmdcRegistrationStatus
  official_name: string | null
  official_qualifications: string | null
  valid_until: string | null
  qualifications_confirmed: boolean
  specialty_confirmed: boolean
  identity_reviewed: boolean
  evidence_reference: string | null
  evidence_note: string | null
}

export const recordPmdcCheck = (id: number, input: PmdcCheckInput) =>
  request<AdminDoctorDetail>(`/admin/doctors/${id}/pmdc-check`, {
    method: 'POST',
    body: JSON.stringify(input),
  })

export const viewDoctorDocument = (id: number, kind: DocumentKind) =>
  openFile(`/admin/doctors/${id}/documents/${kind}`)
