import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Listing, Table } from '../components/records'
import { Card, inputClass } from '../components/ui'
import { api } from '../lib/api'
import { when, type Page } from '../lib/records'

type Entry = {
  id: string
  user_email: string | null
  action: string
  ip_address: string | null
  details: Record<string, unknown>
  created_at: string
}

export default function AuditLogs() {
  const [action, setAction] = useState('')
  const [offset, setOffset] = useState(0)
  const query = useQuery({
    queryKey: ['audit', action, offset],
    queryFn: () => api<Page<Entry>>(`/audit-logs?${new URLSearchParams({ action, offset: String(offset), limit: '25' })}`),
  })
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-bold">Audit Logs</h1>
      <select aria-label="Filter by area" className={`${inputClass} max-w-56`} value={action}
        onChange={(e) => { setAction(e.target.value); setOffset(0) }}>
        <option value="">All activity</option>
        <option value="auth.">Sign-in and passwords</option>
        <option value="users.">User administration</option>
        <option value="sources.">Camera sources</option>
        <option value="videos.">Videos</option>
        <option value="analysis.">Jobs</option>
      </select>
      <Card title="Activity">
        <Listing query={query} onPage={setOffset} empty="No activity recorded.">
          {(items) => (
            <Table head={['Time', 'User', 'Action', 'Details', 'Address']}>
              {items.map((e) => (
                <tr key={e.id}>
                  <td className="whitespace-nowrap">{when(e.created_at)}</td>
                  <td>{e.user_email ?? '—'}</td>
                  <td>{e.action}</td>
                  <td className="max-w-md text-xs break-all text-muted">
                    {Object.entries(e.details).map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(', ') : String(v)}`).join(' · ')}
                  </td>
                  <td>{e.ip_address ?? '—'}</td>
                </tr>
              ))}
            </Table>
          )}
        </Listing>
      </Card>
    </div>
  )
}
