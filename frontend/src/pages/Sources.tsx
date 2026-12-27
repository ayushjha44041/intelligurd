import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { Badge, ConfirmDialog, Details, Listing } from '../components/records'
import { Button, buttonClass, Card, ErrorState, Field, inputClass, Skeleton } from '../components/ui'
import { api } from '../lib/api'
import { useCan, when, type Page, type Source } from '../lib/records'
import { useUi } from '../lib/store'

export function SourceList() {
  const canManage = useCan('sources:manage')
  const [search, setSearch] = useState('')
  const [offset, setOffset] = useState(0)
  const query = useQuery({
    queryKey: ['sources', search, offset],
    queryFn: () => api<Page<Source>>(`/sources?${new URLSearchParams({ search, offset: String(offset), limit: '12' })}`),
    refetchInterval: (q) => (q.state.data?.items.some((s) => s.connection_status === 'checking') ? 2000 : false),
  })
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">Camera Sources</h1>
        {canManage && <Link to="/dashboard/sources/new" className={buttonClass}>Add source</Link>}
      </div>
      <input type="search" aria-label="Search sources" placeholder="Search by name or location" className={`${inputClass} max-w-sm`} value={search}
        onChange={(e) => { setSearch(e.target.value); setOffset(0) }} />
      <Listing query={query} onPage={setOffset} empty={search ? 'No sources match your search.' : 'No camera sources registered yet.'}>
        {(items) => (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {items.map((s) => (
              <Link key={s.id} to={`/dashboard/sources/${s.id}`} className="glass block p-5">
                <h2 className="font-semibold break-words">{s.name}</h2>
                <p className="mb-3 text-sm text-muted">{s.location || 'No location'} · {s.source_type === 'rtsp' ? 'RTSP' : 'Uploaded video'}</p>
                <div className="flex gap-2">
                  <Badge value={s.is_enabled ? 'enabled' : 'disabled'} />
                  {s.source_type === 'rtsp' && <Badge value={s.connection_status} />}
                </div>
              </Link>
            ))}
          </div>
        )}
      </Listing>
    </div>
  )
}

function SourceForm({ source, onSaved }: { source?: Source; onSaved: (s: Source) => void }) {
  const [type, setType] = useState(source?.source_type ?? 'rtsp')
  const save = useMutation({
    mutationFn: (body: object) =>
      source ? api<Source>(`/sources/${source.id}`, body, 'PATCH') : api<Source>('/sources', body),
    onSuccess: onSaved,
    gcTime: 0, // the request can contain a camera password
  })
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = event.currentTarget
    const data = Object.fromEntries(new FormData(form)) as Record<string, string>
    const { stream_url, authorization_confirmed, ...fields } = data
    save.mutate(
      {
        ...fields,
        ...(stream_url ? { stream_url } : {}),
        ...(source ? {} : { source_type: type, authorization_confirmed: authorization_confirmed === 'on' }),
      },
      { onSuccess: () => { const input = form.elements.namedItem('stream_url'); if (input instanceof HTMLInputElement) input.value = '' } },
    )
  }
  return (
    <form onSubmit={submit} className="max-w-xl space-y-4">
      <Field label="Camera name" name="name" minLength={2} maxLength={120} defaultValue={source?.name} />
      <Field label="Location" name="location" maxLength={200} required={false} defaultValue={source?.location} />
      <label className="block space-y-1.5 text-sm">
        <span className="text-muted">Description</span>
        <textarea name="description" maxLength={1000} rows={3} className={inputClass} defaultValue={source?.description} />
      </label>
      {!source && (
        <label className="block space-y-1.5 text-sm">
          <span className="text-muted">Source type</span>
          <select className={inputClass} value={type} onChange={(e) => setType(e.target.value as Source['source_type'])}>
            <option value="rtsp">RTSP / IP camera</option>
            <option value="upload">Uploaded video</option>
          </select>
        </label>
      )}
      {type === 'rtsp' && (
        <>
          <Field label={source ? 'New stream URL (leave empty to keep the current one)' : 'Stream URL'} name="stream_url" type="password"
            autoComplete="off" placeholder="rtsp://user:password@camera-ip:554/path" required={!source} />
          <p className="text-xs text-muted">Stored encrypted. It is never shown again after saving.</p>
          {!source && (
            <label className="flex gap-2 text-sm">
              <input type="checkbox" name="authorization_confirmed" required className="mt-1" />
              I am authorized to access and monitor this camera.
            </label>
          )}
        </>
      )}
      {save.isError && <p role="alert" className="text-sm text-danger">{save.error.message}</p>}
      <Button disabled={save.isPending}>{source ? 'Save changes' : 'Add source'}</Button>
    </form>
  )
}

export function SourceNew() {
  const navigate = useNavigate()
  const toast = useUi((s) => s.toast)
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-bold">Add Camera Source</h1>
      <div className="glass p-5">
        <SourceForm onSaved={(s) => { toast('Source added'); navigate(`/dashboard/sources/${s.id}`) }} />
      </div>
    </div>
  )
}

export function SourceDetail() {
  const { id } = useParams()
  const canManage = useCan('sources:manage')
  const navigate = useNavigate()
  const toast = useUi((s) => s.toast)
  const client = useQueryClient()
  const [confirm, setConfirm] = useState<'delete' | 'toggle' | null>(null)
  const query = useQuery({
    queryKey: ['source', id],
    queryFn: () => api<Source>(`/sources/${id}`),
    refetchInterval: (q) => (q.state.data?.connection_status === 'checking' ? 2000 : false),
  })
  const show = (s: Source) => client.setQueryData(['source', id], s)
  const action = useMutation({
    mutationFn: (run: () => Promise<unknown>) => run(),
    onError: (error) => toast(error.message, 'error'),
  })

  if (query.isPending) return <Skeleton rows={5} />
  if (query.isError) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  const source = query.data

  const remove = () => action.mutate(async () => {
    await api(`/sources/${id}`, undefined, 'DELETE')
    toast('Source deleted')
    navigate('/dashboard/sources')
  })
  const toggle = () => action.mutate(async () => show(await api<Source>(`/sources/${id}`, { is_enabled: !source.is_enabled }, 'PATCH')))
  const check = () => action.mutate(async () => show(await api<Source>(`/sources/${id}/check`, {})))

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="mr-auto text-2xl font-bold break-words">{source.name}</h1>
        {canManage && (
          <>
            {source.source_type === 'rtsp' && source.is_enabled && (
              <Button disabled={action.isPending} onClick={check}>
                {source.connection_status === 'checking' ? 'Check again' : 'Check connection'}
              </Button>
            )}
            <Button disabled={action.isPending} onClick={() => setConfirm('toggle')}>{source.is_enabled ? 'Disable' : 'Enable'}</Button>
            <Button className="!bg-red-700" disabled={action.isPending} onClick={() => setConfirm('delete')}>Delete</Button>
          </>
        )}
      </div>
      <Card title="Details">
        <Details rows={[
          ['Source ID', source.id],
          ['Type', source.source_type === 'rtsp' ? 'RTSP / IP camera' : 'Uploaded video'],
          ['State', <Badge key="s" value={source.is_enabled ? 'enabled' : 'disabled'} />],
          ['Connection', source.source_type === 'rtsp' ? <Badge key="c" value={source.connection_status} /> : 'Not applicable'],
          ['Last checked', when(source.last_checked_at)],
          ['Stream address', source.masked_url ?? (source.source_type === 'rtsp' ? 'Hidden' : 'Not applicable')],
          ['Location', source.location || '—'],
          ['Description', source.description || '—'],
          ['Created by', source.created_by ?? '—'],
          ['Created', when(source.created_at)],
          ['Updated', when(source.updated_at)],
        ]} />
        <p className="mt-4 text-sm"><Link className="underline" to={`/dashboard/videos?source_id=${source.id}`}>Videos from this source</Link></p>
      </Card>
      {canManage && (
        <Card title="Edit source">
          <SourceForm key={source.updated_at} source={source} onSaved={(s) => { show(s); toast('Source updated') }} />
        </Card>
      )}
      {confirm === 'delete' && (
        <ConfirmDialog title="Delete this source?" message="Its uploaded videos are kept but no longer linked to it. This cannot be undone."
          confirmLabel="Delete source" onConfirm={remove} onClose={() => setConfirm(null)} />
      )}
      {confirm === 'toggle' && (
        <ConfirmDialog title={source.is_enabled ? 'Disable this source?' : 'Enable this source?'}
          message={source.is_enabled ? 'Security operators will no longer see it or its videos.' : 'Security operators will be able to see it again.'}
          confirmLabel={source.is_enabled ? 'Disable source' : 'Enable source'} onConfirm={toggle} onClose={() => setConfirm(null)} />
      )}
    </div>
  )
}
