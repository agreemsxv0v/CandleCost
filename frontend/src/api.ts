import { config } from './config'

export const TOKEN_KEY = 'cc-token'
export const getToken = () => localStorage.getItem(TOKEN_KEY)

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message) }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken()
  let res: Response
  try {
    res = await fetch(config.apiUrl + path, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}), ...init.headers },
    })
  } catch {
    throw new ApiError(0, 'Cannot reach the server. Is the backend running?')
  }
  if (res.status === 401 && token) window.dispatchEvent(new Event('cc-unauthorized'))
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    throw new ApiError(res.status, typeof body.detail === 'string' ? body.detail : `Request failed (${res.status})`)
  }
  return res.status === 204 ? (undefined as T) : res.json()
}
