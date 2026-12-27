import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Badge, ConfirmDialog } from '../components/records'
import { Button, Card, EmptyState, ErrorState, Field, inputClass, Skeleton } from '../components/ui'
import { api } from '../lib/api'
import { useAuth, useUi, type User } from '../lib/store'

const PAGE = 20
const ROLES = [
  ['security_operator', 'Security Operator'],
  ['supervisor', 'Supervisor'],
  ['auditor', 'Auditor (read-only)'],
  ['administrator', 'Administrator'],
] as const
type Invite = { email: string; invite_url: string; expires_at: string }

function InviteForm() {
  const toast = useUi((s) => s.toast)
  const invite = useMutation({
    mutationFn: (body: Record<string, FormDataEntryValue>) => api<Invite>('/invitations', body),
    onSuccess: (data) => toast(`Invitation created for ${data.email}`),
    onError: (error) => toast(error.message, 'error'),
    gcTime: 0,
  })
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    invite.mutate(Object.fromEntries(new FormData(event.currentTarget)))
  }
  const copy = (text: string) =>
    navigator.clipboard.writeText(text).then(
      () => toast('Link copied'),
      () => toast('Copy failed. Select the link and copy it.', 'error'),
    )

  return (
    <Card title="Invite a user">
      <form onSubmit={submit} className="grid items-end gap-3 sm:grid-cols-[1fr_14rem_auto]">
        <Field label="Email" name="email" type="email" />
        <label className="block space-y-1.5 text-sm">
          <span className="text-muted">Role</span>
          <select name="role" className={inputClass} defaultValue="security_operator">
            {ROLES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <Button disabled={invite.isPending}>Create invitation</Button>
      </form>
      {invite.data && (
        <div className="mt-4 space-y-2 text-sm">
          <p className="text-muted">
            Send this single-use link to {invite.data.email} over a trusted channel. It expires{' '}
            {new Date(invite.data.expires_at).toLocaleString()}.
          </p>
          <input readOnly aria-label="Invitation link" className={inputClass} value={invite.data.invite_url} />
          <Button onClick={() => copy(invite.data.invite_url)}>Copy link</Button>
        </div>
      )}
    </Card>
  )
}

export default function Users() {
  const canManage = useAuth((s) => s.user?.permissions.includes('users:manage'))
  const me = useAuth((s) => s.user?.id)
  const toast = useUi((s) => s.toast)
  const client = useQueryClient()
  const [pending, setPending] = useState<{ user: User; change: { role?: string; is_active?: boolean } } | null>(null)
  const update = useMutation({
    mutationFn: (p: NonNullable<typeof pending>) => api<User>(`/users/${p.user.id}`, p.change, 'PATCH'),
    onSuccess: (user) => {
      toast(`${user.full_name} updated. They have been signed out.`)
      void client.invalidateQueries({ queryKey: ['users'] })
    },
    onError: (error) => toast(error.message, 'error'),
  })
  const [page, setPage] = useState(0)
  const users = useQuery({
    queryKey: ['users', page],
    queryFn: () => api<User[]>(`/users?limit=${PAGE}&offset=${page * PAGE}`),
  })

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-bold">Users</h1>
      {canManage && <InviteForm />}
      <Card title="Accounts">
        {users.isPending ? (
          <Skeleton />
        ) : users.isError ? (
          <ErrorState message={users.error.message} onRetry={() => void users.refetch()} />
        ) : users.data.length === 0 ? (
          <EmptyState text="No accounts on this page." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-muted">
                <tr>{['Name', 'Email', 'Role', 'Status', 'Actions'].map((h) => <th key={h} className="py-2 pr-4 font-medium">{h}</th>)}</tr>
              </thead>
              <tbody>
                {users.data.map((u) => (
                  <tr key={u.id} className="border-t border-line">
                    <td className="py-2 pr-4">{u.full_name}</td>
                    <td className="py-2 pr-4">{u.email}</td>
                    <td className="py-2 pr-4 capitalize">
                      {canManage && u.id !== me ? (
                        <select aria-label={`Role of ${u.email}`} className={inputClass} value={u.role}
                          onChange={(e) => setPending({ user: u, change: { role: e.target.value } })}>
                          {ROLES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                        </select>
                      ) : u.role.replace('_', ' ')}
                    </td>
                    <td className="py-2 pr-4"><Badge value={u.is_active ? 'enabled' : 'disabled'} /></td>
                    <td className="py-2">
                      {canManage && u.id !== me && (
                        <button className="underline" aria-label={`${u.is_active ? 'Disable' : 'Enable'} ${u.email}`}
                          onClick={() => setPending({ user: u, change: { is_active: !u.is_active } })}>
                          {u.is_active ? 'Disable' : 'Enable'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div className="mt-4 flex items-center gap-3 text-sm">
          <Button disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</Button>
          <span>Page {page + 1}</span>
          <Button disabled={(users.data?.length ?? 0) < PAGE} onClick={() => setPage(page + 1)}>Next</Button>
        </div>
      </Card>
      {pending && (
        <ConfirmDialog
          title={pending.change.role ? 'Change role?' : pending.change.is_active ? 'Enable account?' : 'Disable account?'}
          message={`${pending.user.email}${pending.change.role ? ` will become ${pending.change.role.replace('_', ' ')}` : ''}. Their current sessions end immediately.`}
          confirmLabel="Confirm"
          onConfirm={() => update.mutate(pending)}
          onClose={() => setPending(null)}
        />
      )}
    </div>
  )
}
