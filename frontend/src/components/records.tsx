import type { UseQueryResult } from '@tanstack/react-query'
import { useEffect, useRef, type ReactNode } from 'react'
import type { Page } from '../lib/records'
import { Button, EmptyState, ErrorState, Skeleton } from './ui'

const tones: Record<string, string> = {
  online: 'border-success', ready: 'border-success', completed: 'border-success', enabled: 'border-success',
  checking: 'border-warning', pending: 'border-warning', processing: 'border-warning', pending_validation: 'border-warning',
  unreachable: 'border-danger', rejected: 'border-danger', failed: 'border-danger', disabled: 'border-danger',
}

/** Status is always written out; colour is only a second cue. */
export function Badge({ value }: { value: string }) {
  return (
    <span className={`inline-block rounded-full border px-2.5 py-0.5 text-xs whitespace-nowrap capitalize ${tones[value] ?? 'border-line'}`}>
      {value.replace('_', ' ')}
    </span>
  )
}

export function Pager({ total, limit, offset, onChange }: { total: number; limit: number; offset: number; onChange: (offset: number) => void }) {
  if (total <= limit && offset === 0) return null
  return (
    <div className="mt-4 flex items-center gap-3 text-sm">
      <Button disabled={offset === 0} onClick={() => onChange(Math.max(0, offset - limit))}>Previous</Button>
      <span>{Math.min(offset + 1, total)}–{Math.min(offset + limit, total)} of {total}</span>
      <Button disabled={offset + limit >= total} onClick={() => onChange(offset + limit)}>Next</Button>
    </div>
  )
}

/** Loading, error, empty and paging handling shared by every list. */
export function Listing<T>({ query, empty, onPage, children }: {
  query: UseQueryResult<Page<T>>
  empty: string
  onPage: (offset: number) => void
  children: (items: T[]) => ReactNode
}) {
  if (query.isPending) return <Skeleton />
  if (query.isError) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  const { items, ...paging } = query.data
  return (
    <>
      {items.length ? children(items) : <EmptyState text={empty} />}
      <Pager {...paging} onChange={onPage} />
    </>
  )
}

export function Table({ head, children }: { head: string[]; children: ReactNode }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm [&_td]:border-t [&_td]:border-line [&_td]:py-2.5 [&_td]:pr-4">
        <thead className="text-muted">
          <tr>{head.map((h) => <th key={h} className="py-2 pr-4 font-medium">{h}</th>)}</tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  )
}

export function Details({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2">
      {rows.map(([label, value]) => (
        <div key={label} className="min-w-0">
          <dt className="text-muted">{label}</dt>
          <dd className="break-words">{value}</dd>
        </div>
      ))}
    </dl>
  )
}

export function ConfirmDialog({ title, message, confirmLabel, onConfirm, onClose }: {
  title: string; message: string; confirmLabel: string; onConfirm: () => void; onClose: () => void
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    if (!ref.current?.open) ref.current?.showModal()
  }, [])
  return (
    <dialog ref={ref} onClose={onClose} aria-labelledby="confirm-title" className="m-auto w-[min(26rem,90vw)] rounded-2xl border border-line bg-card p-6 text-ink backdrop:bg-black/60">
      <h2 id="confirm-title" className="text-lg font-bold">{title}</h2>
      <p className="mt-2 text-sm text-muted">{message}</p>
      <div className="mt-5 flex justify-end gap-3">
        <button autoFocus className="rounded-lg border border-line px-4 py-2 text-sm" onClick={onClose}>Cancel</button>
        <Button onClick={() => { onConfirm(); onClose() }}>{confirmLabel}</Button>
      </div>
    </dialog>
  )
}
