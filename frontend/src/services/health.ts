import { request } from '@/services/apiClient'
import type { HealthResponse } from '@/types'

export function fetchHealth(): Promise<HealthResponse> {
  return request<HealthResponse>('/health')
}
