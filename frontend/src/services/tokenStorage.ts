/**
 * Token persistence.
 *
 * "Remember me" keeps the session in localStorage, so it survives closing
 * the browser. Without it the session lives in sessionStorage and ends with
 * the tab. Both are readable by any script on the page, so an XSS bug would
 * steal a session; the production answer is an httpOnly SameSite cookie set
 * by the backend, which also needs CSRF handling. That is listed as a known
 * gap rather than half-built.
 *
 * Everything token-related goes through this module.
 */

const ACCESS_KEY = 'medassist.access_token'
const REFRESH_KEY = 'medassist.refresh_token'

function holder(): Storage {
  // Wherever the refresh token currently lives is where updates go.
  return sessionStorage.getItem(REFRESH_KEY) ? sessionStorage : localStorage
}

export const tokenStorage = {
  getAccess(): string | null {
    return sessionStorage.getItem(ACCESS_KEY) ?? localStorage.getItem(ACCESS_KEY)
  },
  getRefresh(): string | null {
    return sessionStorage.getItem(REFRESH_KEY) ?? localStorage.getItem(REFRESH_KEY)
  },
  set(access: string, refresh: string, remember?: boolean): void {
    const target = remember === undefined ? holder() : remember ? localStorage : sessionStorage
    const other = target === localStorage ? sessionStorage : localStorage
    other.removeItem(ACCESS_KEY)
    other.removeItem(REFRESH_KEY)
    target.setItem(ACCESS_KEY, access)
    target.setItem(REFRESH_KEY, refresh)
  },
  clear(): void {
    for (const store of [localStorage, sessionStorage]) {
      store.removeItem(ACCESS_KEY)
      store.removeItem(REFRESH_KEY)
    }
  },
}
