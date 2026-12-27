/** Mirrors backend app/schemas/doctor.py */

export interface DoctorSummary {
  id: number
  full_name: string
  specialty: string
  city: string | null
  experience_years: number | null
  consultation_fee: string | null
  bio: string | null
  is_verified: boolean
  offers_online: boolean
  offers_in_person: boolean
  public_id: string | null
  degree: string | null
  university: string | null
  graduation_year: number | null
  postgraduate_qualifications: string | null
  additional_specialties: string | null
  previous_affiliations: string | null
  hospital_name: string | null
  clinic_address: string | null
  languages: string | null
  consultation_type: string | null
  rating_average: number | null
  rating_count: number
}

export interface DoctorSearchResult {
  items: DoctorSummary[]
  total: number
  page: number
  page_size: number
}

export interface DoctorFilters {
  q?: string
  specialty?: string
  city?: string
  consult_type?: 'online' | 'in_person'
  max_fee?: number
  page?: number
}

export interface AvailabilityEntry {
  id?: number
  weekday: number
  start_time: string
  end_time: string
  slot_minutes: number
  consult_type: 'in_person' | 'online' | 'both'
}

export interface Slot {
  start: string
  end: string
  consult_type: 'in_person' | 'online'
}

export interface SlotsResponse {
  doctor_id: number
  date: string
  slots: Slot[]
}

export const WEEKDAYS = [
  'Monday',
  'Tuesday',
  'Wednesday',
  'Thursday',
  'Friday',
  'Saturday',
  'Sunday',
] as const
