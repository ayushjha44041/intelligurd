import { useMutation, useQuery } from '@tanstack/react-query'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'
import { Badge, ConfirmDialog, Details, Listing, Table } from '../components/records'
import { Button, buttonClass, Card, ErrorState, inputClass, Skeleton } from '../components/ui'
import { api, uploadVideo } from '../lib/api'
import { active, fileSize, jobName, useCan, when, type Job, type Page, type Source, type Video } from '../lib/records'
import { useUi } from '../lib/store'
import { JobTable } from './Jobs'

export function VideoList() {
  const canUpload = useCan('video:upload')
  const [params] = useSearchParams()
  const sourceId = params.get('source_id') ?? ''
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const [offset, setOffset] = useState(0)
  const query = useQuery({
    queryKey: ['videos', search, status, sourceId, offset],
    queryFn: () => {
      const q = new URLSearchParams({ search, offset: String(offset) })
      if (status) q.set('status', status)
      if (sourceId) q.set('source_id', sourceId)
      return api<Page<Video>>(`/videos?${q}`)
    },
    refetchInterval: (q) => (q.state.data?.items.some((v) => v.status === 'pending_validation') ? 3000 : false),
  })
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">Uploaded Videos</h1>
        {canUpload && <Link to="/dashboard/videos/upload" className={buttonClass}>Upload video</Link>}
      </div>
      <div className="flex flex-wrap gap-3">
        <input type="search" aria-label="Search videos" placeholder="Search by file name" className={`${inputClass} max-w-sm`} value={search}
          onChange={(e) => { setSearch(e.target.value); setOffset(0) }} />
        <select aria-label="Filter by status" className={`${inputClass} max-w-56`} value={status}
          onChange={(e) => { setStatus(e.target.value); setOffset(0) }}>
          <option value="">All statuses</option>
          <option value="pending_validation">Pending validation</option>
          <option value="ready">Ready</option>
          <option value="rejected">Rejected</option>
        </select>
      </div>
      <Card title={sourceId ? 'Videos from one source' : 'Library'}>
        <Listing query={query} onPage={setOffset} empty="No videos found.">
          {(items) => (
            <Table head={['File', 'Source', 'Size', 'Status', 'Uploaded']}>
              {items.map((v) => (
                <tr key={v.id}>
                  <td className="break-all"><Link className="underline" to={`/dashboard/videos/${v.id}`}>{v.original_filename}</Link></td>
                  <td>{v.source_name ?? '—'}</td>
                  <td className="whitespace-nowrap">{fileSize(v.size_bytes)}</td>
                  <td><Badge value={v.status} /></td>
                  <td>{when(v.created_at)}</td>
                </tr>
              ))}
            </Table>
          )}
        </Listing>
      </Card>
    </div>
  )
}

export function VideoUpload() {
  const navigate = useNavigate()
  const toast = useUi((s) => s.toast)
  const [progress, setProgress] = useState(0)
  const abort = useRef<AbortController | null>(null)
  useEffect(() => () => abort.current?.abort(), [])
  const sources = useQuery({
    queryKey: ['sources', 'upload-options'],
    queryFn: () => api<Page<Source>>('/sources?enabled=true&limit=100'),
  })
  const upload = useMutation({
    mutationFn: ({ file, sourceId }: { file: File; sourceId: string }) => {
      abort.current = new AbortController()
      setProgress(0)
      return uploadVideo<{ video: Video }>(file, sourceId, setProgress, abort.current.signal)
    },
    onSuccess: ({ video }) => {
      toast('Upload complete. The file is now being validated.')
      navigate(`/dashboard/videos/${video.id}`)
    },
    onError: (error) => toast(error.message, 'error'),
  })
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    upload.mutate({ file: data.get('file') as File, sourceId: data.get('source') as string })
  }
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-bold">Upload Video</h1>
      <form onSubmit={submit} className="glass max-w-xl space-y-4 p-5">
        <label className="block space-y-1.5 text-sm">
          <span className="text-muted">Video file (MP4, AVI or MOV)</span>
          <input type="file" name="file" required accept=".mp4,.avi,.mov" className={inputClass} disabled={upload.isPending} />
        </label>
        <label className="block space-y-1.5 text-sm">
          <span className="text-muted">Camera source (optional)</span>
          <select name="source" className={inputClass} disabled={upload.isPending}>
            <option value="">None</option>
            {sources.data?.items.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </label>
        <p className="text-xs text-muted">Upload only video you are authorized to process.</p>
        {upload.isPending && (
          <div className="space-y-2 text-sm">
            <progress aria-label="Upload progress" className="w-full" max={100} value={progress} />
            <p>{progress < 100 ? `Uploading: ${progress}%` : 'Saving on the server…'}</p>
            <button type="button" className="underline" onClick={() => abort.current?.abort()}>Cancel upload</button>
          </div>
        )}
        {upload.isError && <p role="alert" className="text-sm text-danger">{upload.error.message}</p>}
        <Button disabled={upload.isPending}>Upload</Button>
      </form>
    </div>
  )
}

export function VideoDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const toast = useUi((s) => s.toast)
  const canStart = useCan('analysis:start')
  const canDelete = useCan('video:delete')
  const canSeeJobs = useCan('analysis:view')
  const [confirm, setConfirm] = useState(false)
  const jobs = useQuery({
    queryKey: ['jobs', 'video', id],
    queryFn: () => api<Page<Job>>(`/analysis?video_id=${id}`),
    enabled: canSeeJobs,
    refetchInterval: (q) => (q.state.data?.items.some((j) => active(j.status)) ? 2000 : false),
  })
  const busy = !!jobs.data?.items.some((j) => active(j.status))
  // Refetch the video whenever a job changes state, so results appear without a reload.
  const jobStates = jobs.data?.items.map((j) => j.status).join()
  const video = useQuery({ queryKey: ['video', id, jobStates], queryFn: () => api<Video>(`/videos/${id}`), placeholderData: (previous) => previous })
  const start = useMutation({
    mutationFn: () => api<Job>('/analysis/start', { video_id: id }),
    onSuccess: () => void jobs.refetch(),
    onError: (error) => toast(error.message, 'error'),
  })
  const remove = useMutation({
    mutationFn: () => api(`/videos/${id}`, undefined, 'DELETE'),
    onSuccess: () => { toast('Video deleted'); navigate('/dashboard/videos') },
    onError: (error) => toast(error.message, 'error'),
  })

  if (video.isPending) return <Skeleton rows={5} />
  if (video.isError) return <ErrorState message={video.error.message} onRetry={() => void video.refetch()} />
  const v = video.data

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="mr-auto text-2xl font-bold break-all">{v.original_filename}</h1>
        {canStart && v.status !== 'rejected' && (
          <Button disabled={busy || start.isPending} onClick={() => start.mutate()}>
            {v.status === 'ready' ? 'Run integrity check' : 'Retry validation'}
          </Button>
        )}
        {canDelete && <Button className="!bg-red-700" disabled={remove.isPending} onClick={() => setConfirm(true)}>Delete</Button>}
      </div>
      {v.status === 'rejected' && <p role="alert" className="glass border-l-4 !border-l-danger p-4 text-sm">File rejected: {v.rejection_reason}</p>}
      <Card title="Video details">
        <Details rows={[
          ['Status', <Badge key="s" value={v.status} />],
          ['Duration', v.duration_seconds == null ? '—' : `${v.duration_seconds} s`],
          ['Frame rate', v.fps == null ? '—' : `${v.fps} FPS`],
          ['Resolution', v.width == null ? '—' : `${v.width} × ${v.height}`],
          ['Codec', v.codec ?? '—'],
          ['Size', fileSize(v.size_bytes)],
          ['Source', v.source_name ?? '—'],
          ['Uploaded by', v.uploaded_by ?? '—'],
          ['Uploaded', when(v.created_at)],
          ['SHA-256', v.sha256],
        ]} />
      </Card>
      {canSeeJobs && (
        <Card title="Processing jobs">
          {jobs.isPending ? <Skeleton /> : jobs.isError ? (
            <ErrorState message={jobs.error.message} onRetry={() => void jobs.refetch()} />
          ) : <JobTable jobs={jobs.data.items} />}
          <p className="mt-3 text-xs text-muted">
            These jobs check the file ({Object.values(jobName).join(' and ').toLowerCase()}). No AI analysis runs yet.
          </p>
        </Card>
      )}
      {confirm && (
        <ConfirmDialog title="Delete this video?" message="The file, its metadata and its job history are permanently removed."
          confirmLabel="Delete video" onConfirm={() => remove.mutate()} onClose={() => setConfirm(false)} />
      )}
    </div>
  )
}
