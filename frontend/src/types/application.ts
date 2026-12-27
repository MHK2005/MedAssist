export type ApplicationStatus =
  | 'pending'
  | 'under_review'
  | 'info_required'
  | 'verified'
  | 'rejected'
  | 'active'
  | 'suspended'
  | 'expired'

export type DocumentKind =
  | 'cnic_front'
  | 'cnic_back'
  | 'pmdc_certificate'
  | 'degree'
  | 'profile_picture'
  | 'specialization_certificate'
  | 'experience_certificate'

export const DOCUMENT_LABELS: Record<DocumentKind, string> = {
  cnic_front: 'CNIC, front',
  cnic_back: 'CNIC, back',
  pmdc_certificate: 'PMDC registration certificate',
  degree: 'MBBS / BDS degree certificate',
  profile_picture: 'Profile photograph',
  specialization_certificate: 'Specialist qualification certificate',
  experience_certificate: 'Experience certificate (optional)',
}

/** What the patient-facing world calls each state. Active is shown as Verified. */
export const STATUS_LABELS: Record<ApplicationStatus, string> = {
  pending: 'Submitted',
  under_review: 'Under review',
  info_required: 'Information required',
  verified: 'Approved, activating',
  rejected: 'Rejected',
  active: 'Verified',
  suspended: 'Suspended',
  expired: 'Credentials expired',
}

export const STATUS_HELP: Record<ApplicationStatus, string> = {
  pending: 'Your application was received and is waiting for an administrator.',
  under_review: 'An administrator is checking your documents and your PMDC registration.',
  info_required: 'The administrator needs more from you. Read the message below, fix it and resubmit.',
  verified: 'Your PMDC registration is verified. The last step is activating your profile.',
  rejected: 'Your application was not approved. Fix the problem below and submit it again.',
  active: 'Your profile is live. Patients can find and book you.',
  suspended: 'Your account is suspended and your profile is hidden. Contact the administrator.',
  expired: 'Your PMDC registration has expired. Renew it, update your documents and resubmit.',
}

export interface UploadedDocument {
  kind: DocumentKind
  filename: string
  size_bytes: number
  uploaded_at: string
}

export interface HistoryEntry {
  action: string
  previous_status: string | null
  new_status: string | null
  reason: string | null
  actor: string
  at: string
}

/** Mirrors GET /doctors/me/verification-status. */
export interface DoctorApplication {
  status: ApplicationStatus
  is_public: boolean
  public_id: string | null
  rejection_reason: string | null
  reverify_reason: string | null
  pmdc_valid_until: string | null
  submitted_at: string | null
  missing_documents: DocumentKind[]
  required_documents: DocumentKind[]
  documents: UploadedDocument[]
  complete: boolean
  can_resubmit: boolean
  history: HistoryEntry[]
}

export interface DoctorMe {
  id: number
  public_id: string | null
  full_name: string
  email: string
  phone: string | null
  email_verified: boolean
  phone_verified: boolean
  specialty: string
  license_number: string
  cnic_last4: string | null
  degree: string | null
  university: string | null
  graduation_year: number | null
  postgraduate_qualifications: string | null
  additional_certifications: string | null
  additional_specialties: string | null
  previous_affiliations: string | null
  experience_years: number | null
  bio: string | null
  hospital_name: string | null
  clinic_address: string | null
  city: string | null
  languages: string | null
  consultation_type: 'online' | 'in_clinic' | 'both' | null
  consultation_fee: string | null
  status: ApplicationStatus
  reverify_reason: string | null
  pmdc_valid_until: string | null
  has_photo: boolean
  rating_average: number | null
  rating_count: number
}

export type PmdcRegistrationStatus = 'valid' | 'expired' | 'suspended' | 'invalid' | 'not_checked'

export interface PmdcCheck {
  id: number
  result: 'passed' | 'failed' | 'inconclusive'
  registration_status: PmdcRegistrationStatus
  official_name: string | null
  official_qualifications: string | null
  valid_until: string | null
  name_match: boolean
  qualifications_confirmed: boolean
  specialty_confirmed: boolean
  identity_reviewed: boolean
  evidence_reference: string | null
  evidence_note: string | null
  problems: string | null
  checked_at: string
  checked_by_id: number | null
  source: string
}

export interface AuditEntry {
  admin_id: number | null
  admin_name: string | null
  actor: string
  action: string
  previous_status: string | null
  new_status: string | null
  reason: string | null
  at: string
}

export interface AppNotification {
  id: number
  title: string
  body: string
  link: string | null
  read: boolean
  created_at: string
}
