export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

function getErrorMessage(data, fallback) {
  if (typeof data?.detail === 'string') return data.detail
  if (Array.isArray(data?.detail)) {
    return data.detail.map(issue => issue.msg).filter(Boolean).join('; ') || fallback
  }
  return fallback
}

export async function apiRequest(path, options = {}) {
  const { auth = true, ...requestOptions } = options
  const headers = new Headers(requestOptions.headers || {})
  const token = auth ? localStorage.getItem('access_token') : null

  if (token) headers.set('Authorization', `Bearer ${token}`)

  const response = await fetch(path, { ...requestOptions, headers })
  if (response.status === 204) return null

  const contentType = response.headers.get('content-type') || ''
  const data = contentType.includes('application/json')
    ? await response.json()
    : await response.text()

  if (!response.ok) {
    if (response.status === 401 && auth) {
      window.dispatchEvent(new Event('auth:unauthorized'))
    }
    const message = getErrorMessage(data, `Request failed (${response.status})`)
    throw new ApiError(message, response.status)
  }

  return data
}

export function jsonRequest(method, payload) {
  return {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  }
}
