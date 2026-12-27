import { AlertTriangle, Inbox, type LucideIcon } from 'lucide-react'
import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode } from 'react'
import { useUi } from '../lib/store'

export const buttonClass =
  'inline-flex items-center justify-center gap-2 rounded-lg bg-action px-4 py-2.5 text-sm font-semibold text-white transition hover:brightness-110 disabled:opacity-50'

export function Button({ className = '', ...props }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button className={`${buttonClass} ${className}`} {...props} />
}

export const inputClass = 'w-full rounded-lg border border-line bg-bg2 px-3 py-2.5 text-sm'

export function Field({ label, ...props }: InputHTMLAttributes<HTMLInputElement> & { label: string }) {
  return (
    <label className="block space-y-1.5 text-sm">
      <span className="text-muted">{label}</span>
      <input className={inputClass} required {...props} />
    </label>
  )
}

export function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="glass p-5">
      <h2 className="mb-3 text-sm font-semibold">{title}</h2>
      {children}
    </section>
  )
}

export function EmptyState({ text, icon: Icon = Inbox }: { text: string; icon?: LucideIcon }) {
  return (
    <div className="grid place-items-center gap-2 py-8 text-center text-sm text-muted">
      <Icon aria-hidden className="size-6" />
      <p>{text}</p>
    </div>
  )
}

export function ErrorState({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div role="alert" className="grid place-items-center gap-3 py-8 text-sm">
      <AlertTriangle aria-hidden className="size-6 text-warning" />
      <p>{message}</p>
      <Button onClick={onRetry}>Try again</Button>
    </div>
  )
}

export function Skeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div aria-busy="true" aria-label="Loading" className="space-y-3 p-2">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="h-8 animate-pulse rounded-lg bg-line" />
      ))}
    </div>
  )
}

export function Toasts() {
  const toasts = useUi((s) => s.toasts)
  return (
    <div aria-live="polite" className="fixed right-4 bottom-4 z-50 space-y-2">
      {toasts.map((t) => (
        <div
          key={t.id}
          className={`glass max-w-sm border-l-4 px-4 py-3 text-sm ${t.kind === 'error' ? 'border-l-danger' : 'border-l-success'}`}
        >
          {t.message}
        </div>
      ))}
    </div>
  )
}
