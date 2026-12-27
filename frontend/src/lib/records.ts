import { useAuth } from './store'

export type Page<T> = { items: T[]; total: number; limit: number; offset: number }

export type Source = {
  id: string
  name: string
  description: string
  location: string
  source_type: 'rtsp' | 'upload'
  masked_url: string | null
  is_enabled: boolean
  connection_status: 'unknown' | 'checking' | 'online' | 'unreachable'
  last_checked_at: string | null
  created_by: string | null
  created_at: string
  updated_at: string
}

export type Video = {
  id: string
  source_id: string | null
  source_name: string | null
  uploaded_by: string | null
  original_filename: string
  size_bytes: number
  sha256: string
  status: 'pending_validation' | 'ready' | 'rejected'
  rejection_reason: string | null
  duration_seconds: number | null
  fps: number | null
  width: number | null
  height: number | null
  codec: string | null
  created_at: string
}

export type Job = {
  id: string
  video_id: string
  video_name: string
  job_type: 'metadata' | 'integrity_check'
  status: 'pending' | 'processing' | 'completed' | 'failed'
  attempts: number
  error_message: string | null
  result: { frames_decoded?: number; intact?: boolean } | null
  created_at: string
  finished_at: string | null
}

export const useCan = (permission: string) =>
  useAuth((s) => !!s.user?.permissions.includes(permission))

export const when = (value: string | null) => (value ? new Date(value).toLocaleString() : '—')

export const fileSize = (bytes: number) =>
  bytes >= 1024 ** 2 ? `${(bytes / 1024 ** 2).toFixed(1)} MB` : `${Math.ceil(bytes / 1024)} KB`

export const jobName = { metadata: 'Metadata extraction', integrity_check: 'Integrity check' }

export const active = (status: string) => status === 'pending' || status === 'processing'
