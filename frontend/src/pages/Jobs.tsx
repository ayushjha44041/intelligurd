import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { Badge, Listing, Table } from '../components/records'
import { Card, inputClass } from '../components/ui'
import { api } from '../lib/api'
import { active, jobName, when, type Job, type Page } from '../lib/records'

function outcome(job: Job) {
  if (job.error_message) return job.error_message
  if (job.status !== 'completed') return '—'
  if (job.job_type === 'metadata') return 'Metadata saved'
  const frames = job.result?.frames_decoded
  return job.result?.intact ? `${frames} frames decoded, no errors` : `${frames} frames decoded, with decode errors`
}

export function JobTable({ jobs }: { jobs: Job[] }) {
  if (!jobs.length) return <p className="py-4 text-sm text-muted">No jobs yet.</p>
  return (
    <Table head={['Video', 'Job', 'Status', 'Outcome', 'Attempts', 'Created']}>
      {jobs.map((j) => (
        <tr key={j.id}>
          <td className="break-all"><Link className="underline" to={`/dashboard/videos/${j.video_id}`}>{j.video_name}</Link></td>
          <td>{jobName[j.job_type]}</td>
          <td><Badge value={j.status} /></td>
          <td>{outcome(j)}</td>
          <td>{j.attempts}</td>
          <td>{when(j.created_at)}</td>
        </tr>
      ))}
    </Table>
  )
}

export default function Jobs() {
  const [status, setStatus] = useState('')
  const [offset, setOffset] = useState(0)
  const query = useQuery({
    queryKey: ['jobs', status, offset],
    queryFn: () => api<Page<Job>>(`/analysis?offset=${offset}${status && `&status=${status}`}`),
    refetchInterval: (q) => (q.state.data?.items.some((j) => active(j.status)) ? 2000 : 15_000),
  })
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-bold">Processing Jobs</h1>
      <select aria-label="Filter by status" className={`${inputClass} max-w-56`} value={status}
        onChange={(e) => { setStatus(e.target.value); setOffset(0) }}>
        <option value="">All statuses</option>
        {['pending', 'processing', 'completed', 'failed'].map((s) => <option key={s} value={s} className="capitalize">{s}</option>)}
      </select>
      <Card title="Queue">
        <Listing query={query} onPage={setOffset} empty="No processing jobs.">{(items) => <JobTable jobs={items} />}</Listing>
      </Card>
    </div>
  )
}
