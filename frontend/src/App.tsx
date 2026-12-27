import { lazy, Suspense, useEffect, type ReactNode } from 'react'
import { Link, Route, Routes } from 'react-router'
import DashboardLayout from './components/DashboardLayout'
import Protected from './components/Protected'
import { Skeleton, Toasts } from './components/ui'
import { useUi } from './lib/store'
import { ForgotPassword, Login, Register, ResetPassword } from './pages/Auth'
import Dashboard from './pages/Dashboard'
import AuditLogs from './pages/AuditLogs'
import Jobs from './pages/Jobs'
import { Planned, Settings } from './pages/Other'
import { SourceDetail, SourceList, SourceNew } from './pages/Sources'
import { VideoDetail, VideoList, VideoUpload } from './pages/Videos'
import Users from './pages/Users'

const Landing = lazy(() => import('./pages/Landing'))

const guard = (permission: string, page: ReactNode) => (
  <Protected permission={permission}>{page}</Protected>
)

const planned = [
  ['video-analysis', 'video:view', 'AI Video Analysis Studio', 3],
  ['alerts', 'alerts:view', 'Alert Management', 4],
  ['alerts/:id', 'alerts:view', 'Alert Detail', 4],
  ['scene-configuration', 'scenes:manage', 'Scene Configuration', 3],
  ['analytics', 'analytics:view', 'Analytics and Research', 5],
] as const

export default function App() {
  const theme = useUi((s) => s.theme)
  useEffect(() => {
    document.documentElement.dataset.theme = theme
  }, [theme])

  return (
    <>
      <Suspense fallback={<Skeleton rows={6} />}>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />
          <Route path="/reset-password" element={<ResetPassword />} />
          <Route
            path="/dashboard"
            element={
              <Protected>
                <DashboardLayout />
              </Protected>
            }
          >
            <Route index element={guard('dashboard:view', <Dashboard />)} />
            <Route path="users" element={guard('users:view', <Users />)} />
            <Route path="sources" element={guard('sources:view', <SourceList />)} />
            <Route path="sources/new" element={guard('sources:manage', <SourceNew />)} />
            <Route path="sources/:id" element={guard('sources:view', <SourceDetail />)} />
            <Route path="videos" element={guard('video:view', <VideoList />)} />
            <Route path="videos/upload" element={guard('video:upload', <VideoUpload />)} />
            <Route path="videos/:id" element={guard('video:view', <VideoDetail />)} />
            <Route path="jobs" element={guard('analysis:view', <Jobs />)} />
            <Route path="audit-logs" element={guard('audit:view', <AuditLogs />)} />
            <Route path="settings" element={guard('dashboard:view', <Settings />)} />
            {planned.map(([path, permission, title, phase]) => (
              <Route key={path} path={path} element={guard(permission, <Planned title={title} phase={phase} />)} />
            ))}
          </Route>
          <Route
            path="*"
            element={
              <main className="p-10">
                <h1 className="text-2xl font-bold">Page not found</h1>
                <Link to="/" className="underline">Go home</Link>
              </main>
            }
          />
        </Routes>
      </Suspense>
      <Toasts />
    </>
  )
}
