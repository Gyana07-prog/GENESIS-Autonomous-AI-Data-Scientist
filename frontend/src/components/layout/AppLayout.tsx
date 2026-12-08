import React, { useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  Activity,
  BarChart3,
  Bot,
  Brain,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Database,
  FileText,
  FlaskConical,
  FolderKanban,
  LayoutDashboard,
  Loader2,
  LogOut,
  Menu,
  MessageSquareCode,
  Moon,
  PackageCheck,
  Settings as SettingsIcon,
  Sliders,
  Sparkles,
  Sun,
  Wand2,
  X,
} from 'lucide-react'
import { api } from '../../services/api'
import { useAppStore } from '../../stores/appStore'

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/projects', label: 'Projects', icon: FolderKanban },
  { to: '/datasets', label: 'Dataset Explorer', icon: Database },
  { to: '/cleaning', label: 'Data Cleaning', icon: Wand2 },
  { to: '/eda', label: 'EDA Studio', icon: BarChart3 },
  { to: '/features', label: 'Feature Engineering', icon: Sliders },
  { to: '/ml-lab', label: 'ML Laboratory', icon: Brain },
  { to: '/automl', label: 'AutoML Experiments', icon: FlaskConical },
  { to: '/agents', label: 'AI Agent Control Center', icon: Bot },
  { to: '/explainable-ai', label: 'Explainable AI', icon: Sparkles },
  { to: '/chat', label: 'GENESIS AI Chat', icon: MessageSquareCode },
  { to: '/simulation', label: 'Simulation Studio', icon: Cpu },
  { to: '/models', label: 'Model Registry', icon: PackageCheck },
  { to: '/monitoring', label: 'Model Monitoring', icon: Activity },
  { to: '/reports', label: 'Reports', icon: FileText },
  { to: '/settings', label: 'Settings', icon: SettingsIcon },
]

export const AppLayout: React.FC = () => {
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const navigate = useNavigate()
  const {
    user,
    logout,
    activeProjectId,
    setActiveProjectId,
    activeDatasetId,
    setActiveDatasetId,
    theme,
    toggleTheme,
    toasts,
    removeToast,
  } = useAppStore()

  const { data: projects = [] } = useQuery({
    queryKey: ['projects'],
    queryFn: async () => (await api.get('/projects')).data,
  })

  const { data: datasets = [] } = useQuery({
    queryKey: ['datasets', activeProjectId],
    enabled: !!activeProjectId,
    queryFn: async () => (await api.get(`/datasets/project/${activeProjectId}`)).data,
  })

  const { data: summary } = useQuery({
    queryKey: ['dashboard-summary'],
    queryFn: async () => (await api.get('/projects/dashboard/summary')).data,
    refetchInterval: 5000,
  })

  React.useEffect(() => {
    if (!activeProjectId && projects.length > 0) {
      setActiveProjectId(projects[0].id)
    }
  }, [projects, activeProjectId, setActiveProjectId])

  React.useEffect(() => {
    if (datasets.length > 0 && (!activeDatasetId || !datasets.some((d: any) => d.id === activeDatasetId))) {
      setActiveDatasetId(datasets[0].id)
    }
  }, [datasets, activeDatasetId, setActiveDatasetId])

  const SidebarContent = (
    <>
      <div className="flex items-center justify-between px-4 h-14 border-b border-slate-200 dark:border-slate-800">
        {!collapsed && (
          <div className="flex items-center gap-2.5">
            <div className="h-7 w-7 rounded-lg bg-gradient-to-br from-sky-500 to-violet-600 flex items-center justify-center text-white font-bold text-sm shadow-sm">
              G
            </div>
            <div>
              <div className="font-bold tracking-wider text-sm bg-gradient-to-r from-sky-400 to-violet-400 bg-clip-text text-transparent">
                GENESIS
              </div>
              <div className="text-[10px] text-slate-400 leading-none">Autonomous AI DS</div>
            </div>
          </div>
        )}
        <button
          onClick={() => setCollapsed(!collapsed)}
          className="hidden md:inline-flex p-1.5 rounded-md hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-400"
          title="Toggle sidebar"
        >
          {collapsed ? <ChevronRight size={18} /> : <ChevronLeft size={18} />}
        </button>
        <button
          onClick={() => setMobileOpen(false)}
          className="md:hidden p-1.5 rounded-md hover:bg-slate-800 text-slate-400"
        >
          <X size={18} />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto py-2 px-2 space-y-0.5">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2 rounded-lg text-xs font-medium transition-all ${
                  isActive
                    ? 'bg-sky-500/15 text-sky-400 border border-sky-500/30 shadow-sm'
                    : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800/70'
                }`
              }
              title={item.label}
            >
              <Icon size={16} className="shrink-0" />
              {!collapsed && <span className="truncate">{item.label}</span>}
            </NavLink>
          )
        })}
      </nav>
    </>
  )

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50 text-slate-900 dark:bg-genesis-bg dark:text-slate-100">
      {/* Desktop Collapsible Sidebar */}
      <aside
        className={`hidden md:flex flex-col border-r border-slate-200 dark:border-slate-800 bg-white dark:bg-genesis-card transition-all duration-200 ${
          collapsed ? 'w-16' : 'w-64'
        }`}
      >
        {SidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex md:hidden">
          <div className="fixed inset-0 bg-black/60" onClick={() => setMobileOpen(false)} />
          <aside className="relative z-50 w-64 flex flex-col bg-white dark:bg-genesis-card border-r border-slate-800">
            {SidebarContent}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col overflow-hidden">
        <header className="h-14 border-b border-slate-200 dark:border-slate-800 bg-white/85 dark:bg-genesis-card/85 backdrop-blur px-4 md:px-6 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 overflow-x-auto">
            <button
              onClick={() => setMobileOpen(true)}
              className="md:hidden p-1.5 rounded-lg border border-slate-700 text-slate-300"
              title="Open menu"
            >
              <Menu size={18} />
            </button>

            <div className="flex items-center gap-2">
              <span className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold hidden sm:inline">
                Project:
              </span>
              <select
                value={activeProjectId || ''}
                onChange={(e) => setActiveProjectId(e.target.value || null)}
                className="bg-slate-100 dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded-md px-2.5 py-1.5 text-xs font-medium focus:outline-none focus:ring-2 focus:ring-sky-500 max-w-[160px]"
              >
                <option value="">Select project...</option>
                {projects.map((p: any) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>

            {datasets.length > 0 && (
              <div className="flex items-center gap-2">
                <span className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold hidden lg:inline">
                  Dataset:
                </span>
                <select
                  value={activeDatasetId || ''}
                  onChange={(e) => setActiveDatasetId(e.target.value || null)}
                  className="bg-slate-100 dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded-md px-2.5 py-1.5 text-xs font-medium focus:outline-none focus:ring-2 focus:ring-sky-500 max-w-[180px]"
                >
                  {datasets.map((d: any) => (
                    <option key={d.id} value={d.id}>
                      {d.name} ({d.row_count}×{d.column_count})
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            {(summary?.active_jobs ?? 0) > 0 && (
              <button
                onClick={() => navigate('/ml-lab')}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-sky-500/15 border border-sky-500/30 text-sky-400 text-[11px] font-medium"
              >
                <Loader2 size={12} className="animate-spin" /> {summary.active_jobs} active job
              </button>
            )}
            <button
              onClick={toggleTheme}
              className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
              title="Toggle theme"
            >
              {theme === 'dark' ? <Sun size={15} className="text-amber-400" /> : <Moon size={15} className="text-slate-700" />}
            </button>
            <div className="text-xs text-right hidden sm:block">
              <div className="font-semibold">{user?.full_name}</div>
              <div className="text-slate-400 text-[10px]">{user?.email}</div>
            </div>
            <button
              onClick={() => {
                logout()
                navigate('/login')
              }}
              className="p-2 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-rose-500/10"
              title="Sign out"
            >
              <LogOut size={15} />
            </button>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-4 md:p-6">
          <Outlet />
        </main>
      </div>

      {/* Toast Notifications */}
      <div className="fixed bottom-4 right-4 z-50 space-y-2 max-w-sm">
        {toasts.map((t) => (
          <div
            key={t.id}
            className={`flex items-center gap-2 px-4 py-3 rounded-lg shadow-lg border text-xs font-medium ${
              t.type === 'success'
                ? 'bg-emerald-950/95 border-emerald-500/40 text-emerald-200'
                : t.type === 'error'
                ? 'bg-rose-950/95 border-rose-500/40 text-rose-200'
                : 'bg-slate-900/95 border-sky-500/40 text-sky-200'
            }`}
          >
            <CheckCircle2 size={15} className="shrink-0" />
            <span className="flex-1">{t.message}</span>
            <button onClick={() => removeToast(t.id)}>
              <X size={14} />
            </button>
          </div>
        ))}
      </div>
    </div>
  )
}
