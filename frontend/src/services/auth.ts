import { api } from './api'
import type { User } from '../types'

type AuthResponse = { access_token: string; token_type: string; user: User }

/** Read optional display metadata from the cached profile and ignore malformed values. */
export function readStoredUser(): { role?: string; name?: string } {
  const raw = localStorage.getItem('user')
  if (!raw) return {}
  try {
    const parsed: unknown = JSON.parse(raw)
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return {}
    const candidate = parsed as Record<string, unknown>
    return {
      role: typeof candidate.role === 'string' ? candidate.role : undefined,
      name: typeof candidate.name === 'string' ? candidate.name : undefined,
    }
  } catch {
    return {}
  }
}

/** Persist the issued access token and user profile after successful authentication. */
export async function login(email: string, password: string): Promise<AuthResponse> {
  const result = await api<AuthResponse>('/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) })
  localStorage.setItem('access_token', result.access_token)
  localStorage.setItem('user', JSON.stringify(result.user))
  return result
}

/** Create a learner account and persist its new access token and profile. */
export async function register(name: string, email: string, password: string): Promise<AuthResponse> {
  const result = await api<AuthResponse>('/auth/register', { method: 'POST', body: JSON.stringify({ name, email, password }) })
  localStorage.setItem('access_token', result.access_token)
  localStorage.setItem('user', JSON.stringify(result.user))
  return result
}

/** Attempt server revocation, then always clear browser credentials locally. */
export async function logout() {
  try { await api<void>('/auth/logout', { method: 'POST' }) } catch { /* revoke locally when the API is unavailable */ }
  localStorage.removeItem('access_token')
  localStorage.removeItem('user')
}
