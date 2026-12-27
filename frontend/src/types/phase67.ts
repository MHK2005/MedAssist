import type {
  ApplicationStatus,
  AuditEntry,
  DocumentKind,
  PmdcCheck,
  UploadedDocument,
} from '@/types/application'
/** Mirrors backend app/schemas/consultation.py and record.py. */

export interface Room {
  room_name: string
  jitsi_domain: string
  jitsi_url: string
  display_name: string
  subject: string
  role: 'patient' | 'doctor'
  valid_until: string
}

export interface LinkedAssessment {
  session_id: string
  status: string
  emergency_flagged: boolean
  started_at: string
  transcript: Array<{ role: string; content: string }>
  collected: string[]
  conditions: Array<{ name: string; score: number; rationale: string }>
  engine_type: string | null
  model_version: string | null
  knowledge_base: string | null
  disclaimer: string
}

export type RecordType = 'lab_report' | 'prescription' | 'imaging' | 'other'

export interface MedicalRecord {
  id: number
  patient_id: number
  title: string
  record_type: RecordType
  original_filename: string
  mime_type: string
  size_bytes: number
  created_at: string
}

export const RECORD_TYPES: ReadonlyArray<{ value: RecordType; label: string }> = [
  { value: 'lab_report', label: 'Lab report' },
  { value: 'prescription', label: 'Prescription' },
  { value: 'imaging', label: 'Scan or image' },
  { value: 'other', label: 'Other' },
]

export interface AdminStats {
  patients: number
  doctors: number
  doctors_pending_verification: number
  doctors_by_status?: Record<string, number>
  appointments_by_status: Record<string, number>
  assessments_by_status: Record<string, number>
  assessments_escalated: number
  results_by_engine: Record<string, number>
  medical_records: number
}

export interface AdminDoctor {
  id: number
  public_id: string | null
  full_name: string
  email: string
  phone: string | null
  specialty: string
  /** The PMDC registration number. */
  license_number: string
  city: string | null
  status: ApplicationStatus
  is_verified: boolean
  cnic_last4: string | null
  degree: string | null
  postgraduate_qualifications: string | null
  missing_documents: DocumentKind[]
  documents_complete: boolean
  submitted_at: string | null
  registered_at: string
  reverify_reason: string | null
  latest_check: PmdcCheck | null
}

export interface AdminDoctorDetail extends AdminDoctor {
  cnic: string | null
  university: string | null
  graduation_year: number | null
  experience_years: number | null
  consultation_fee: string | null
  hospital_name: string | null
  clinic_address: string | null
  languages: string | null
  bio: string | null
  additional_certifications: string | null
  additional_specialties: string | null
  previous_affiliations: string | null
  consultation_type: string | null
  email_verified: boolean
  phone_verified: boolean
  consent_given_at: string | null
  pmdc_valid_until: string | null
  pmdc_website: string
  approval_blockers: string[]
  checks: PmdcCheck[]
  audit: AuditEntry[]
  rejection_reason: string | null
  reviewed_at: string | null
  required_documents: DocumentKind[]
  documents: UploadedDocument[]
  allowed_next: ApplicationStatus[]
}
