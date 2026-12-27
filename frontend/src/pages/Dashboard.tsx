import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { Card, EmptyState } from '../components/ui'
import { api } from '../lib/api'
import { useAuth } from '../lib/store'

// Real totals from the list endpoints, each shown only to users allowed to read it.
const live = [
  ['Registered cameras', '/sources?limit=1&source_type=rtsp', 'sources:view', '/dashboard/sources'],
  ['Active video sources', '/sources?limit=1&enabled=true', 'sources:view', '/dashboard/sources'],
  ['Uploaded videos', '/videos?limit=1', 'video:view', '/dashboard/videos'],
  ['Processing jobs', '/analysis?limit=1', 'analysis:view', '/dashboard/jobs'],
  ['Jobs waiting', '/analysis?limit=1&status=pending', 'analysis:view', '/dashboard/jobs'],
  ['Jobs processing', '/analysis?limit=1&status=processing', 'analysis:view', '/dashboard/jobs'],
  ['Jobs failed', '/analysis?limit=1&status=failed', 'analysis:view', '/dashboard/jobs'],
] as const

const later = [
  ['Candidate alerts', 4], ['Awaiting review', 4], ['Confirmed events', 4], ['Dismissed alerts', 4],
] as const

const panels = [
  ['Event trends', 5], ['Event category distribution', 5], ['Daily alert statistics', 5],
  ['Camera activity', 5], ['Processing latency', 5], ['Model performance', 5], ['Recent alerts', 4],
] as const

function LiveStat({ label, path, to }: { label: string; path: string; to: string }) {
  const query = useQuery({
    queryKey: ['total', path],
    queryFn: () => api<{ total: number }>(path),
    refetchInterval: 15_000,
  })
  return (
    <Link to={to} className="glass block p-4">
      <p className="text-sm text-muted">{label}</p>
      <p className="text-2xl font-bold">{query.data?.total ?? '—'}</p>
      <p className="text-xs text-muted">{query.isError ? 'Could not load' : 'From the database'}</p>
    </Link>
  )
}

export default function Dashboard() {
  const user = useAuth((s) => s.user)!
  const health = useQuery({
    queryKey: ['health'],
    queryFn: async () => {
      const response = await fetch('/api/health')
      if (!response.ok) throw new Error()
      return true
    },
    refetchInterval: 30_000,
    retry: false,
  })
  const state = health.isPending
    ? ['Checking', 'bg-muted']
    : health.isError
      ? ['Unreachable', 'bg-danger']
      : ['Connected', 'bg-success']

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-bold">Command Center</h1>
        <p role="status" className="flex items-center gap-2 text-sm">
          <span className={`size-2 rounded-full ${state[1]}`} /> API and database: {state[0]}
        </p>
      </div>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {live.filter(([, , permission]) => user.permissions.includes(permission)).map(([label, path, , to]) => (
          <LiveStat key={label} label={label} path={path} to={to} />
        ))}
        {later.map(([label, phase]) => (
          <div key={label} className="glass p-4">
            <p className="text-sm text-muted">{label}</p>
            <p className="text-2xl font-bold">—</p>
            <p className="text-xs text-muted">No data source until Phase {phase}</p>
          </div>
        ))}
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        {panels.map(([title, phase]) => (
          <Card key={title} title={title}>
            <EmptyState text={`Not collected yet. Planned for Phase ${phase}.`} />
          </Card>
        ))}
      </div>
    </div>
  )
}
