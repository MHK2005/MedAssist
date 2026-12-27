export const Role = {
  Patient: 'patient',
  Doctor: 'doctor',
  Admin: 'admin',
} as const

export type Role = (typeof Role)[keyof typeof Role]

/** Mirrors backend app/schemas/common.py HealthResponse. */
export interface HealthResponse {
  status: string
  app: string
  version: string
  environment: string
  database: 'connected' | 'unreachable' | 'not_configured'
}

/** Mirrors app/schemas/auth.py PatientProfileOut. */
export interface PatientProfile {
  date_of_birth: string | null
  gender: string | null
  city: string | null
}

/** Mirrors app/schemas/auth.py DoctorProfileOut. */
export interface DoctorProfile {
  specialty: string
  license_number: string
  bio: string | null
  experience_years: number | null
  consultation_fee: string | null
  city: string | null
  is_verified: boolean
  application_status: string
  rejection_reason: string | null
  degree: string | null
  university: string | null
  graduation_year: number | null
  hospital_name: string | null
  clinic_address: string | null
  languages: string | null
  cnic_last4: string | null
  public_id: string | null
  consultation_type: string | null
  postgraduate_qualifications: string | null
  reverify_reason: string | null
}

/** Mirrors app/schemas/auth.py UserOut. */
export interface User {
  id: number
  email: string
  role: Role
  full_name: string
  phone: string | null
  is_active: boolean
  email_verified_at: string | null
  phone_verified_at: string | null
  patient_profile: PatientProfile | null
  doctor_profile: DoctorProfile | null
}

export interface TokenPair {
  access_token: string
  refresh_token: string
  token_type: 'bearer'
}

export interface AuthResponse extends TokenPair {
  user: User
  dev_verification_link?: string | null
}

export interface PatientRegisterPayload {
  role: 'patient'
  email: string
  password: string
  full_name: string
  phone?: string | null
  date_of_birth?: string | null
  gender?: string | null
  city?: string | null
}

export interface ScheduleWindow {
  weekday: number
  start_time: string
  end_time: string
  slot_minutes: number
  consult_type: 'in_person' | 'online' | 'both'
}

export interface DoctorRegisterPayload {
  role: 'doctor'
  email: string
  password: string
  full_name: string
  surname?: string | null
  phone: string
  specialty: string
  /** The PMDC registration number. */
  license_number: string
  cnic: string
  degree: 'MBBS' | 'BDS'
  university: string
  graduation_year: number
  postgraduate_qualifications?: string | null
  additional_certifications?: string | null
  additional_specialties?: string | null
  previous_affiliations?: string | null
  hospital_name?: string | null
  clinic_address?: string | null
  languages?: string | null
  bio?: string | null
  experience_years?: number | null
  consultation_type: 'online' | 'in_clinic' | 'both'
  consultation_fee: string
  city?: string | null
  availability: ScheduleWindow[]
  accept_terms: boolean
  accept_privacy: boolean
  declare_accurate: boolean
  authorize_verification: boolean
}

export type RegisterPayload = PatientRegisterPayload | DoctorRegisterPayload

/** Keep in step with backend app/core/constants.py SPECIALTIES. */
export const SPECIALTIES: ReadonlyArray<{ value: string; label: string }> = [
  { value: 'cardiology', label: 'Cardiology' },
  { value: 'dermatology', label: 'Dermatology' },
  { value: 'endocrinology', label: 'Endocrinology' },
  { value: 'ent', label: 'ENT' },
  { value: 'gastroenterology', label: 'Gastroenterology' },
  { value: 'general_medicine', label: 'General medicine' },
  { value: 'gynecology', label: 'Gynecology' },
  { value: 'neurology', label: 'Neurology' },
  { value: 'oncology', label: 'Oncology' },
  { value: 'ophthalmology', label: 'Ophthalmology' },
  { value: 'orthopedics', label: 'Orthopedics' },
  { value: 'pediatrics', label: 'Pediatrics' },
  { value: 'psychiatry', label: 'Psychiatry' },
  { value: 'pulmonology', label: 'Pulmonology' },
  { value: 'urology', label: 'Urology' },
]
