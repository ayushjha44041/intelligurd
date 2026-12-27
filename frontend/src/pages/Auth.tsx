import { useMutation } from '@tanstack/react-query'
import { ShieldCheck } from 'lucide-react'
import { useState, type FormEvent, type ReactNode } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { Button, Field } from '../components/ui'
import { api, startSession } from '../lib/api'
import { useUi } from '../lib/store'

function Shell({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main className="aurora grid min-h-screen place-items-center p-5">
      <div className="glass w-full max-w-sm p-7">
        <Link to="/" className="mb-6 flex items-center gap-2 font-bold">
          <ShieldCheck className="size-6 text-accent" /> IntelliGuard AI
        </Link>
        <h1 className="mb-5 text-xl font-bold">{title}</h1>
        {children}
      </div>
    </main>
  )
}

/** Uncontrolled form: values are read on submit. */
function useForm(action: (values: Record<string, string>) => Promise<unknown>) {
  const mutation = useMutation({ mutationFn: action, gcTime: 0 })
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    mutation.mutate(Object.fromEntries(new FormData(event.currentTarget)) as Record<string, string>)
  }
  return { onSubmit, ...mutation }
}

function FormError({ error }: { error: Error | null }) {
  return error ? <p role="alert" className="text-sm text-danger">{error.message}</p> : null
}

/** Read the one-time token from the URL fragment. */
function useHashToken() {
  const { hash } = useLocation()
  const [token] = useState(() => new URLSearchParams(hash.slice(1)).get('token') ?? '')
  return token
}

export function Login() {
  const navigate = useNavigate()
  const from = (useLocation().state as { from?: string } | null)?.from ?? '/dashboard'
  const form = useForm(async (values) => {
    await startSession('/auth/login', values)
    navigate(from, { replace: true })
  })
  return (
    <Shell title="Sign in">
      <form onSubmit={form.onSubmit} className="space-y-4">
        <Field label="Email" name="email" type="email" autoComplete="username" />
        <Field label="Password" name="password" type="password" autoComplete="current-password" />
        <FormError error={form.error} />
        <Button className="w-full" disabled={form.isPending}>Sign in</Button>
      </form>
      <div className="mt-4 flex justify-between text-sm text-muted">
        <Link to="/forgot-password">Forgot password?</Link>
        <Link to="/register">Have an invitation?</Link>
      </div>
    </Shell>
  )
}

export function Register() {
  const navigate = useNavigate()
  const token = useHashToken()
  const form = useForm(async (values) => {
    await startSession('/auth/register', { ...values, token })
    navigate('/dashboard', { replace: true })
  })
  return (
    <Shell title="Accept your invitation">
      {token ? (
        <form onSubmit={form.onSubmit} className="space-y-4">
          <Field label="Full name" name="full_name" autoComplete="name" minLength={2} />
          <Field label="Password (12+ characters)" name="password" type="password" autoComplete="new-password" minLength={12} />
          <FormError error={form.error} />
          <Button className="w-full" disabled={form.isPending}>Create account</Button>
        </form>
      ) : (
        <p className="text-sm text-muted">
          Registration is by invitation. Open the link your administrator sent you.
        </p>
      )}
      <p className="mt-4 text-sm"><Link to="/login">Back to sign in</Link></p>
    </Shell>
  )
}

export function ForgotPassword() {
  const form = useForm((values) => api<{ message: string }>('/auth/forgot-password', values))
  return (
    <Shell title="Reset your password">
      {form.isSuccess ? (
        <p role="status" className="text-sm">{(form.data as { message: string }).message}</p>
      ) : (
        <form onSubmit={form.onSubmit} className="space-y-4">
          <Field label="Email" name="email" type="email" autoComplete="username" />
          <FormError error={form.error} />
          <Button className="w-full" disabled={form.isPending}>Send reset link</Button>
        </form>
      )}
      <p className="mt-4 text-sm"><Link to="/login">Back to sign in</Link></p>
    </Shell>
  )
}

export function ResetPassword() {
  const navigate = useNavigate()
  const token = useHashToken()
  const toast = useUi((s) => s.toast)
  const form = useForm(async (values) => {
    await api('/auth/reset-password', { ...values, token })
    toast('Password updated. Sign in with your new password.')
    navigate('/login', { replace: true })
  })
  return (
    <Shell title="Choose a new password">
      {token ? (
        <form onSubmit={form.onSubmit} className="space-y-4">
          <Field label="New password (12+ characters)" name="password" type="password" autoComplete="new-password" minLength={12} />
          <FormError error={form.error} />
          <Button className="w-full" disabled={form.isPending}>Update password</Button>
        </form>
      ) : (
        <p className="text-sm text-muted">This link is incomplete. Request a new one.</p>
      )}
      <p className="mt-4 text-sm"><Link to="/forgot-password">Request a new link</Link></p>
    </Shell>
  )
}
