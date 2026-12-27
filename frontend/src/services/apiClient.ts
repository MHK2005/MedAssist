import { tokenStorage } from '@/services/tokenStorage'
import type { TokenPair } from '@/types'

const baseUrl = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000/api/v1'

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

/** Called when a refresh fails, so AuthContext can drop the session. */
let onSessionExpired: (() => void) | null = null

export function setSessionExpiredHandler(handler: () => void): void {
  onSessionExpired = handler
}

async function parseError(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown }
    if (typeof body.detail === 'string') return body.detail
    // FastAPI validation errors arrive as a list of objects.
    if (Array.isArray(body.detail)) {
      const first = body.detail[0] as { msg?: string; loc?: string[] } | undefined
      if (first?.msg) {
        const field = first.loc?.filter((part) => part !== 'body').join('.')
        return field ? `${field}: ${first.msg}` : first.msg
      }
    }
  } catch {
    // No JSON body.
  }
  return `Request failed with status ${response.status}`
}

async function send(path: string, init: RequestInit, token: string | null): Promise<Response> {
  // A FormData body must not get a JSON content type. The browser sets the
  // multipart boundary itself, and overriding it breaks every upload.
  const isForm = init.body instanceof FormData
  const headers: Record<string, string> = {
    ...(isForm ? {} : { 'Content-Type': 'application/json' }),
    ...((init.headers as Record<string, string>) ?? {}),
  }
  if (token) headers.Authorization = `Bearer ${token}`

  return fetch(`${baseUrl}${path}`, { ...init, headers })
}

/** Single-flight refresh, so ten parallel 401s produce one refresh call. */
let refreshInFlight: Promise<boolean> | null = null

async function refreshSession(): Promise<boolean> {
  if (refreshInFlight) return refreshInFlight

  refreshInFlight = (async () => {
    const refreshToken = tokenStorage.getRefresh()
    if (!refreshToken) return false

    const response = await fetch(`${baseUrl}/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: refreshToken }),
    })

    if (!response.ok) {
      tokenStorage.clear()
      onSessionExpired?.()
      return false
    }

    const tokens = (await response.json()) as TokenPair
    tokenStorage.set(tokens.access_token, tokens.refresh_token)
    return true
  })().finally(() => {
    refreshInFlight = null
  })

  return refreshInFlight
}

export interface RequestOptions extends RequestInit {
  /** Skip the Authorization header and the refresh retry. */
  anonymous?: boolean
}

async function authorised(path: string, options: RequestOptions): Promise<Response> {
  const { anonymous = false, ...init } = options

  let response = await send(path, init, anonymous ? null : tokenStorage.getAccess())

  // One retry, and only for an expired access token on an authenticated call.
  if (response.status === 401 && !anonymous && tokenStorage.getRefresh()) {
    const refreshed = await refreshSession()
    if (refreshed) {
      response = await send(path, init, tokenStorage.getAccess())
    }
  }

  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status)
  }
  return response
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const response = await authorised(path, options)
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

/**
 * Download a protected file and hand it to the browser.
 *
 * A plain link cannot carry the bearer token, so the file is fetched with
 * it, turned into an object URL, and opened from there.
 */
export async function downloadFile(path: string, filename: string): Promise<void> {
  const response = await authorised(path, {})
  const url = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

/**
 * Open a protected file (a PDF or image) in a new tab.
 *
 * The tab is opened first, inside the click, so the popup blocker allows it,
 * and pointed at the file once it has been fetched with the bearer token.
 */
export async function openFile(path: string): Promise<void> {
  const tab = window.open('about:blank', '_blank')
  try {
    const response = await authorised(path, {})
    const url = URL.createObjectURL(await response.blob())
    if (tab) tab.location.href = url
    setTimeout(() => URL.revokeObjectURL(url), 60_000)
  } catch (error) {
    tab?.close()
    throw error
  }
}

/** A protected image as an object URL, for use in <img src>. Caller revokes it. */
export async function fetchBlobUrl(path: string): Promise<string> {
  const response = await authorised(path, {})
  return URL.createObjectURL(await response.blob())
}
