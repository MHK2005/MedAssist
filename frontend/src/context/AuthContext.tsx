import { createContext, useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'

import { setSessionExpiredHandler } from '@/services/apiClient'
import * as authApi from '@/services/auth'
import { tokenStorage } from '@/services/tokenStorage'
import type { AuthResponse, RegisterPayload, User } from '@/types'

interface AuthContextValue {
  user: User | null
  /** True until the stored token has been checked against the API. */
  isLoading: boolean
  login: (
    email: string,
    password: string,
    options?: { expectRole?: 'patient' | 'doctor' | 'admin'; remember?: boolean },
  ) => Promise<User>
  register: (payload: RegisterPayload) => Promise<AuthResponse>
  /** Re-read the signed-in user, for example after a status change. */
  refreshUser: () => Promise<void>
  logout: () => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [isLoading, setIsLoading] = useState(true)

  const logout = useCallback(() => {
    tokenStorage.clear()
    // The next person on this computer must not see the last one's chat.
    sessionStorage.removeItem('medassist.assistant.chat')
    setUser(null)
  }, [])

  // A token in storage proves nothing on its own: it may be expired or
  // belong to a deleted account. Ask the API who it belongs to before
  // treating the person as signed in.
  useEffect(() => {
    let cancelled = false

    async function restoreSession() {
      if (!tokenStorage.getAccess()) {
        setIsLoading(false)
        return
      }
      try {
        const me = await authApi.fetchMe()
        if (!cancelled) setUser(me)
      } catch {
        tokenStorage.clear()
        if (!cancelled) setUser(null)
      } finally {
        if (!cancelled) setIsLoading(false)
      }
    }

    setSessionExpiredHandler(() => setUser(null))
    void restoreSession()

    return () => {
      cancelled = true
    }
  }, [])

  const login = useCallback(
    async (
      email: string,
      password: string,
      options?: { expectRole?: 'patient' | 'doctor' | 'admin'; remember?: boolean },
    ) => {
      const response = await authApi.login(email, password, options?.expectRole)
      tokenStorage.set(response.access_token, response.refresh_token, options?.remember ?? true)
      setUser(response.user)
      return response.user
    },
    [],
  )

  const register = useCallback(async (payload: RegisterPayload) => {
    const response = await authApi.register(payload)
    tokenStorage.set(response.access_token, response.refresh_token, true)
    setUser(response.user)
    return response
  }, [])

  const refreshUser = useCallback(async () => {
    try {
      setUser(await authApi.fetchMe())
    } catch {
      /* the session handler deals with an expired token */
    }
  }, [])

  const value = useMemo(
    () => ({ user, isLoading, login, register, refreshUser, logout }),
    [user, isLoading, login, register, refreshUser, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
