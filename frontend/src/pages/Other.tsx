import { Construction } from 'lucide-react'
import { Card, EmptyState, inputClass } from '../components/ui'
import { useUi } from '../lib/store'

export function Settings() {
  const { theme, setTheme } = useUi()
  return (
    <div className="max-w-md space-y-5">
      <h1 className="text-2xl font-bold">Settings</h1>
      <Card title="Appearance">
        <label className="block space-y-1.5 text-sm">
          <span className="text-muted">Theme</span>
          <select className={inputClass} value={theme} onChange={(e) => setTheme(e.target.value as 'dark' | 'light')}>
            <option value="dark">Dark</option>
            <option value="light">Light</option>
          </select>
        </label>
      </Card>
    </div>
  )
}

export function Planned({ title, phase }: { title: string; phase: number }) {
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-bold">{title}</h1>
      <div className="glass p-5">
        <EmptyState icon={Construction} text={`This module is not built yet. It is planned for Phase ${phase}.`} />
      </div>
    </div>
  )
}
