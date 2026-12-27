import { create } from 'zustand'

export type User = {
  id: string
  email: string
  full_name: string
  role: string
  permissions: string[]
  is_active: boolean
  created_at: string
}

type AuthState = {
  status: 'unknown' | 'authenticated' | 'anonymous' | 'error'
  token: string | null
  user: User | null
  signIn: (s: { access_token: string; user: User }) => void
  signOut: (status: 'anonymous' | 'error') => void
}

/** The access token lives in memory only; the refresh token is an HttpOnly cookie. */
export const useAuth = create<AuthState>((set) => ({
  status: 'unknown',
  token: null,
  user: null,
  signIn: (s) => set({ status: 'authenticated', token: s.access_token, user: s.user }),
  signOut: (status) => set({ status, token: null, user: null }),
}))

type Theme = 'dark' | 'light'
type Toast = { id: number; message: string; kind: 'success' | 'error' }

function stored(key: string) {
  try {
    return localStorage.getItem(key)
  } catch {
    return null
  }
}

function persist(key: string, value: string) {
  try {
    localStorage.setItem(key, value)
  } catch {
    /* preference only */
  }
}

type UiState = {
  theme: Theme
  collapsed: boolean
  toasts: Toast[]
  setTheme: (t: Theme) => void
  toggleSidebar: () => void
  toast: (message: string, kind?: Toast['kind']) => void
}

let nextId = 0

export const useUi = create<UiState>((set, get) => ({
  theme: stored('ig-theme') === 'light' ? 'light' : 'dark',
  collapsed: stored('ig-collapsed') === '1',
  toasts: [],
  setTheme: (theme) => {
    persist('ig-theme', theme)
    set({ theme })
  },
  toggleSidebar: () => {
    persist('ig-collapsed', get().collapsed ? '0' : '1')
    set({ collapsed: !get().collapsed })
  },
  toast: (message, kind = 'success') => {
    const id = ++nextId
    set({ toasts: [...get().toasts, { id, message, kind }] })
    setTimeout(() => set({ toasts: get().toasts.filter((t) => t.id !== id) }), 5000)
  },
}))
