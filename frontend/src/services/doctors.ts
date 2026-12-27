import { request } from '@/services/apiClient'
import type {
  AvailabilityEntry,
  DoctorFilters,
  DoctorSearchResult,
  DoctorSummary,
  SlotsResponse,
} from '@/types/doctor'

function toQuery(filters: DoctorFilters): string {
  const params = new URLSearchParams()
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      params.set(key, String(value))
    }
  })
  const query = params.toString()
  return query ? `?${query}` : ''
}

export function searchDoctors(filters: DoctorFilters): Promise<DoctorSearchResult> {
  return request<DoctorSearchResult>(`/doctors${toQuery(filters)}`, { anonymous: true })
}

export function fetchDoctor(id: number): Promise<DoctorSummary> {
  return request<DoctorSummary>(`/doctors/${id}`, { anonymous: true })
}

export function fetchSpecialties(): Promise<Array<{ value: string; label: string }>> {
  return request<Array<{ value: string; label: string }>>('/doctors/specialties', {
    anonymous: true,
  })
}

export function fetchSlots(
  doctorId: number,
  date: string,
  consultType?: string,
): Promise<SlotsResponse> {
  const suffix = consultType ? `&consult_type=${consultType}` : ''
  return request<SlotsResponse>(`/doctors/${doctorId}/slots?date=${date}${suffix}`, {
    anonymous: true,
  })
}

export function fetchMyDoctorProfile(): Promise<DoctorSummary> {
  return request<DoctorSummary>('/doctors/me')
}

export function fetchMyAvailability(): Promise<AvailabilityEntry[]> {
  return request<AvailabilityEntry[]>('/doctors/me/availability')
}

export function replaceMyAvailability(
  entries: AvailabilityEntry[],
): Promise<AvailabilityEntry[]> {
  return request<AvailabilityEntry[]>('/doctors/me/availability', {
    method: 'PUT',
    body: JSON.stringify({
      entries: entries.map(({ weekday, start_time, end_time, slot_minutes, consult_type }) => ({
        weekday,
        start_time,
        end_time,
        slot_minutes,
        consult_type,
      })),
    }),
  })
}
