import { request } from '@/services/apiClient'

export interface ChatTurn {
  role: 'user' | 'assistant'
  content: string
}

export interface DoctorCard {
  id: number
  full_name: string
  specialty: string
  specialty_label: string
  city: string | null
  fee: number | null
  rating: number | null
  rating_count: number
  online: boolean
  in_person: boolean
}

export interface ChatReply {
  reply: string
  doctors: DoctorCard[]
  emergency: boolean
}

export const fetchAssistantStatus = () => request<{ enabled: boolean }>('/assistant/status')

export const sendChat = (messages: ChatTurn[]) =>
  request<ChatReply>('/assistant/chat', { method: 'POST', body: JSON.stringify({ messages }) })
