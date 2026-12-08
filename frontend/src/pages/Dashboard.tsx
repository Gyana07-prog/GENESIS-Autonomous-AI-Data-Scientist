import React from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  Activity,
  ArrowRight,
  Brain,
  CheckCircle2,
  Circle,
  Database,
  FlaskConical,
  FolderKanban,
} from 'lucide-react'
import axios from 'axios'
import { api } from '../services/api'
import { useAppStore } from '../stores/appStore'
import { Badge, Card, LoadingSkeleton, StatCard } from '../components/common/UI'

export const Dashboard: React.FC = () => {
  const navigate = useNavigate()
  const { activeProjectId } = useAppStore()

  const { data: summary, isLoading } = useQuery({
    queryKey: ['dashboard-summary'],
    queryFn: async () => (await api.get('/projects/dashboard/summary')).data,
    refetchInterval: 5000,
  })

  const { data: health } = useQuery({
    queryKey: ['system-health'],
    queryFn: async () => (await axios.get('/health')).data,
  })

  const { data: models = [] } = useQuery({
    queryKey: ['project-models', activeProjectId],
    enabled: !!activeProjectId,
    queryFn: async () => (await api.get(`/models/project/${activeProjectId}`)).data,
  })

  if (isLoading) return <LoadingSkeleton lines={6} />

  const workflowSteps = [
    { label: 'Create Project', done: (summary?.project_count ?? 0) > 0, to: '/projects' },
    { label: 'Upload Dataset', done: (summary?.dataset_count ?? 0) > 0, to: '/datasets' },
    { label: 'Clean & Version', done: (summary?.dataset_count ?? 0) > 0, to: '/cleaning' },
    { label: 'Explore (EDA)', done: (summary?.dataset_count ?? 0) > 0, to: '/eda' },
    { label: 'Train ML / AutoML', done: (summary?.experiment_count ?? 0) > 0, to: '/ml-lab' },
    { label: 'Explain & Deploy', done: models.some((m: any) => m.is_deployed), to: '/models' },
    { label: 'Export Report', done: false, to: '/reports' },
  ]

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold">GENESIS Command Overview</h1>
          <p className="text-xs text-slate-400">From Raw Data to Intelligent Decisions — Live platform telemetry</p>
        </div>
        <div className="flex items-center gap-2">
          <Badge label={`System: ${health?.status || 'checking'}`} tone="success" />
          <Badge label={`LLM: ${health?.llm_provider || 'none (deterministic)'}`} tone="info" />
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <StatCard
          label="Projects"
          value={summary?.project_count ?? 0}
          icon={<FolderKanban size={20} />}
          accent="from-sky-500/20 to-blue-500/10 text-sky-400"
        />
        <StatCard
          label="Datasets"
          value={summary?.dataset_count ?? 0}
          icon={<Database size={20} />}
          accent="from-emerald-500/20 to-teal-500/10 text-emerald-400"
        />
        <StatCard
          label="Experiments"
          value={summary?.experiment_count ?? 0}
          icon={<FlaskConical size={20} />}
          accent="from-violet-500/20 to-purple-500/10 text-violet-400"
        />
        <StatCard
          label="Trained Models"
          value={summary?.model_count ?? 0}
          icon={<Brain size={20} />}
          accent="from-amber-500/20 to-orange-500/10 text-amber-400"
        />
        <StatCard
          label="Active Jobs"
          value={summary?.active_jobs ?? 0}
          icon={<Activity size={20} />}
          accent="from-cyan-500/20 to-sky-500/10 text-cyan-400"
        />
      </div>

      <Card title="Autonomous Data Science Lifecycle" subtitle="Click any stage to jump directly into that studio">
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2.5">
          {workflowSteps.map((st, idx) => (
            <button
              key={st.label}
              onClick={() => navigate(st.to)}
              className={`text-left p-3 rounded-lg border transition-all text-xs ${
                st.done
                  ? 'border-emerald-500/30 bg-emerald-500/5 hover:bg-emerald-500/10'
                  : 'border-slate-800 bg-slate-900/50 hover:border-sky-500/40'
              }`}
            >
              <div className="flex items-center justify-between mb-1.5">
                <span className="text-[10px] text-slate-400 font-mono">0{idx + 1}</span>
                {st.done ? <CheckCircle2 size={14} className="text-emerald-400" /> : <Circle size={14} className="text-slate-600" />}
              </div>
              <div className="font-semibold text-slate-200 flex items-center justify-between">
                <span className="truncate">{st.label}</span>
                <ArrowRight size={12} className="text-slate-500 shrink-0" />
              </div>
            </button>
          ))}
        </div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="Active Project Model Summary" subtitle="Latest trained models & evaluation scores">
          {models.length > 0 ? (
            <div className="space-y-2 text-xs">
              {models.slice(0, 6).map((m: any) => (
                <div key={m.id} className="p-2.5 rounded-lg bg-slate-900/60 border border-slate-800 flex items-center justify-between gap-3">
                  <div>
                    <div className="font-semibold">{m.name}</div>
                    <div className="text-[11px] text-slate-400">
                      {m.task_type} • {Object.entries(m.metrics || {}).slice(0, 3).map(([k, v]) => `${k}: ${v}`).join(' | ')}
                    </div>
                  </div>
                  <Badge label={m.is_deployed ? 'production' : m.is_baseline ? 'baseline' : 'staging'} tone={m.is_deployed ? 'success' : 'info'} />
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-400">No models trained in the active project yet.</p>
          )}
        </Card>

        <Card title="Recent Platform Activity" subtitle="Audited actions across projects, datasets, models, and reports">
          {summary?.recent_activities?.length ? (
            <div className="divide-y divide-slate-200 dark:divide-slate-800">
              {summary.recent_activities.map((act: any) => (
                <div key={act.id} className="py-2.5 flex items-center justify-between text-xs">
                  <div className="flex items-center gap-3">
                    <Badge label={act.action} tone="info" />
                    <span className="text-slate-400">{act.resource_type}</span>
                  </div>
                  <span className="text-slate-500">{new Date(act.created_at).toLocaleString()}</span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-400">No recent activities yet. Create a project and upload a dataset to begin.</p>
          )}
        </Card>
      </div>
    </div>
  )
}
