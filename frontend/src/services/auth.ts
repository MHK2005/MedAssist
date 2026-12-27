import { request } from '@/services/apiClient'
import type { AuthResponse, RegisterPayload, User } from '@/types'

export function register(payload: RegisterPayload): Promise<AuthResponse> {
  return request<AuthResponse>('/auth/register', {
    method: 'POST',
    body: JSON.stringify(payload),
    anonymous: true,
  })
}

export function login(
  email: string,
  password: string,
  expectRole?: 'patient' | 'doctor' | 'admin',
): Promise<AuthResponse> {
  return request<AuthResponse>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password, expect_role: expectRole ?? null }),
    anonymous: true,
  })
}

export function fetchMe(): Promise<User> {
  return request<User>('/auth/me')
}

export const forgotPassword = (email: string) =>
  request<{ message: string; dev_reset_link: string | null }>('/auth/password/forgot', {
    method: 'POST',
    body: JSON.stringify({ email }),
    anonymous: true,
  })

export const resetPassword = (token: string, newPassword: string) =>
  request<{ reset: boolean }>('/auth/password/reset', {
    method: 'POST',
    body: JSON.stringify({ token, new_password: newPassword }),
    anonymous: true,
  })

export const verifyEmail = (token: string) =>
  request<{ verified: boolean }>('/auth/email/verify', {
    method: 'POST',
    body: JSON.stringify({ token }),
    anonymous: true,
  })

export const resendVerification = () =>
  request<{
    already_verified: boolean
    dev_verification_link: string | null
    email_configured?: boolean
  }>('/auth/email/send-verification', { method: 'POST' })

export const phoneStatus = () =>
  request<{ available: boolean; verified: boolean }>('/auth/phone/status')

export const sendPhoneOtp = () => request<{ sent: boolean }>('/auth/phone/send-otp', { method: 'POST' })

export const verifyPhoneOtp = (code: string) =>
  request<{ verified: boolean }>('/auth/phone/verify-otp', {
    method: 'POST',
    body: JSON.stringify({ code }),
  })
