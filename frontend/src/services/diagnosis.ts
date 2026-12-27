import { request } from '@/services/apiClient'
import type { Assessment, SessionSummary, Turn } from '@/types/diagnosis'

export function startSession(): Promise<Turn> {
  return request<Turn>('/diagnosis/sessions', { method: 'POST' })
}

export function sendMessage(sessionId: string, content: string): Promise<Turn> {
  return request<Turn>(`/diagnosis/sessions/${sessionId}/messages`, {
    method: 'POST',
    body: JSON.stringify({ content }),
  })
}

export function completeSession(sessionId: string): Promise<Assessment> {
  return request<Assessment>(`/diagnosis/sessions/${sessionId}/complete`, { method: 'POST' })
}

export function fetchResult(sessionId: string): Promise<Assessment> {
  return request<Assessment>(`/diagnosis/sessions/${sessionId}/result`)
}

export function listSessions(): Promise<SessionSummary[]> {
  return request<SessionSummary[]>('/diagnosis/sessions')
}
