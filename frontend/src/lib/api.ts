import { useAuth, type User } from './store'

const API_BASE = import.meta.env.VITE_API_URL || ""

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message)
  }
}

type Session = { access_token: string; user: User }

function send(path: string, body?: unknown, method = body === undefined ? 'GET' : 'POST') {
  const headers: Record<string, string> = {}
  const token = useAuth.getState().token
  if (token) headers.Authorization = `Bearer ${token}`
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  return fetch(`${API_BASE}/api/v1${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
    credentials: 'same-origin',
  })
}

async function parse<T>(response: Response): Promise<T> {
  if (response.status === 204) return undefined as T
  let data: { detail?: unknown } | null = null
  try {
    data = await response.json()
  } catch {
    /* non-JSON proxy or error page */
  }
  if (!response.ok) {
    const message = typeof data?.detail === 'string' ? data.detail : `Request failed (${response.status})`
    throw new ApiError(response.status, message)
  }
  return data as T
}

let refreshing: Promise<boolean> | null = null

/** Refresh tokens rotate, so only one refresh may run at a time, across tabs too. */
export function refreshSession(): Promise<boolean> {
  refreshing ??= (async () => {
    const run = async () => {
      try {
        useAuth.getState().signIn(await parse<Session>(await send('/auth/refresh', {})))
        return true
      } catch (error) {
        const rejected = error instanceof ApiError && error.status === 401
        useAuth.getState().signOut(rejected ? 'anonymous' : 'error')
        return false
      }
    }
    return navigator.locks ? navigator.locks.request('ig-refresh', run) : run()
  })().finally(() => {
    refreshing = null
  })
  return refreshing
}

export async function api<T>(path: string, body?: unknown, method?: string): Promise<T> {
  let response = await send(path, body, method)
  if (response.status === 401 && !path.startsWith('/auth/') && (await refreshSession())) {
    response = await send(path, body, method)
  }
  return parse<T>(response)
}

export async function startSession(path: '/auth/login' | '/auth/register', body: unknown) {
  useAuth.getState().signIn(await api<Session>(path, body))
}

export async function logout() {
  await api('/auth/logout', {})
  useAuth.getState().signOut('anonymous')
}

/** Upload a file as the raw request body. fetch() cannot report upload progress, XHR can. */
export async function uploadVideo<T>(
  file: File,
  sourceId: string,
  onProgress: (percent: number) => void,
  signal: AbortSignal,
): Promise<T> {
  await api('/users/me') // renews an expired access token before a long transfer
  const query = new URLSearchParams({ filename: file.name })
  if (sourceId) query.set('source_id', sourceId)
  return new Promise<T>((resolve, reject) => {
    // Cancelled while the session was being renewed: no later "abort" event will arrive.
    if (signal.aborted) return reject(new ApiError(0, 'Upload cancelled'))
    const xhr = new XMLHttpRequest()
    xhr.open('POST', `${API_BASE}/api/v1/videos/upload?${query}`)
    xhr.setRequestHeader('Authorization', `Bearer ${useAuth.getState().token}`)
    xhr.setRequestHeader('Content-Type', 'application/octet-stream')
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(Math.round((e.loaded / e.total) * 100))
    xhr.onload = () => {
      let data: { detail?: unknown } | null = null
      try {
        data = JSON.parse(xhr.responseText)
      } catch {
        /* a proxy error page */
      }
      if (xhr.status === 201) return resolve(data as T)
      const fallback = xhr.status === 413 ? 'The file is too large' : 'Upload failed'
      reject(new ApiError(xhr.status, typeof data?.detail === 'string' ? data.detail : fallback))
    }
    xhr.onerror = () => reject(new ApiError(0, 'The connection was lost during the upload'))
    xhr.onabort = () => reject(new ApiError(0, 'Upload cancelled'))
    signal.addEventListener('abort', () => xhr.abort())
    xhr.send(file)
  })
}
