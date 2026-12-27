import { motion } from 'framer-motion'
import {
  Bell, ChartColumn, Film, ListChecks, Cctv, FileSearch, LayoutDashboard, LogOut, Menu, PanelLeft, Settings,
  ShieldAlert, ShieldCheck, SlidersHorizontal, Users, Video, X,
} from 'lucide-react'
import { useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router'
import { logout } from '../lib/api'
import { useAuth, useUi } from '../lib/store'
import { EmptyState } from './ui'

const nav = [
  { to: '/dashboard', label: 'Command Center', icon: LayoutDashboard, permission: 'dashboard:view' },
  { to: '/dashboard/sources', label: 'Video Sources', icon: Cctv, permission: 'sources:view' },
  { to: '/dashboard/videos', label: 'Videos', icon: Film, permission: 'video:view' },
  { to: '/dashboard/jobs', label: 'Processing Jobs', icon: ListChecks, permission: 'analysis:view' },
  { to: '/dashboard/video-analysis', label: 'Analysis Studio', icon: Video, permission: 'video:view', phase: 3 },
  { to: '/dashboard/alerts', label: 'Alerts', icon: ShieldAlert, permission: 'alerts:view', phase: 4 },
  { to: '/dashboard/scene-configuration', label: 'Scenes', icon: SlidersHorizontal, permission: 'scenes:manage', phase: 3 },
  { to: '/dashboard/analytics', label: 'Analytics', icon: ChartColumn, permission: 'analytics:view', phase: 5 },
  { to: '/dashboard/users', label: 'Users', icon: Users, permission: 'users:view' },
  { to: '/dashboard/audit-logs', label: 'Audit Logs', icon: FileSearch, permission: 'audit:view' },
  { to: '/dashboard/settings', label: 'Settings', icon: Settings, permission: 'dashboard:view' },
]

export default function DashboardLayout() {
  const user = useAuth((s) => s.user)!
  const { collapsed, toggleSidebar, toast } = useUi()
  const [mobileOpen, setMobileOpen] = useState(false)
  const [notifications, setNotifications] = useState(false)
  const { pathname } = useLocation()

  const links = (compact: boolean) => (
    <nav aria-label="Dashboard" className="space-y-1">
      {nav
        .filter((item) => user.permissions.includes(item.permission))
        .map(({ to, label, icon: Icon, phase }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/dashboard'}
            title={label}
            aria-label={label}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm ${isActive ? 'bg-action text-white' : 'text-muted hover:bg-line hover:text-ink'}`
            }
          >
            <Icon aria-hidden className="size-5 shrink-0" />
            {!compact && <span className="mr-auto">{label}</span>}
            {!compact && phase && <span className="text-xs opacity-70">Phase {phase}</span>}
          </NavLink>
        ))}
    </nav>
  )

  const brand = (compact: boolean) => (
    <Link to="/" className="mb-6 flex items-center gap-2 px-3 font-bold" aria-label="IntelliGuard AI home">
      <ShieldCheck className="size-6 shrink-0 text-accent" />
      {!compact && <span>IntelliGuard AI</span>}
    </Link>
  )

  return (
    <div className="aurora flex min-h-screen">
      <aside className={`hidden shrink-0 border-r border-line bg-bg2 p-3 md:block ${collapsed ? 'w-16' : 'w-64'}`}>
        {brand(collapsed)}
        {links(collapsed)}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 md:hidden" onKeyDown={(e) => e.key === 'Escape' && setMobileOpen(false)}>
          <button aria-label="Close menu" className="absolute inset-0 bg-black/60" onClick={() => setMobileOpen(false)} />
          <aside className="relative h-full w-64 bg-bg2 p-3">
            <button autoFocus aria-label="Close menu" className="float-right p-1" onClick={() => setMobileOpen(false)}>
              <X className="size-5" />
            </button>
            {brand(false)}
            {links(false)}
          </aside>
        </div>
      )}

      <div className="min-w-0 flex-1">
        <header className="flex items-center gap-3 border-b border-line px-4 py-3">
          <button className="p-1 md:hidden" aria-label="Open menu" onClick={() => setMobileOpen(true)}>
            <Menu className="size-5" />
          </button>
          <button className="hidden p-1 md:block" aria-label="Toggle sidebar" aria-pressed={collapsed} onClick={toggleSidebar}>
            <PanelLeft className="size-5" />
          </button>
          <div className="mr-auto min-w-0 text-sm">
            <p className="truncate font-semibold">{user.full_name}</p>
            <p className="text-muted capitalize">{user.role.replace('_', ' ')}</p>
          </div>
          <div className="relative">
            <button className="p-2" aria-label="Notifications" aria-expanded={notifications} onClick={() => setNotifications(!notifications)}>
              <Bell className="size-5" />
            </button>
            {notifications && (
              <div className="absolute right-0 z-30 w-72 rounded-xl border border-line bg-card p-3">
                <EmptyState text="No notifications. Alert notifications arrive in Phase 4." />
              </div>
            )}
          </div>
          <button className="p-2" aria-label="Sign out" onClick={() => logout().catch((e) => toast(e.message, 'error'))}>
            <LogOut className="size-5" />
          </button>
        </header>
        <motion.main key={pathname} initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="p-4 sm:p-6">
          <Outlet />
        </motion.main>
      </div>
    </div>
  )
}
