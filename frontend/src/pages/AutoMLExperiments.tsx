import React, { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { ChevronRight, FlaskConical } from 'lucide-react'
import { api, getApiError } from '../services/api'
import { useAppStore } from '../stores/appStore'
import { Badge, Card, EmptyState } from '../components/common/UI'

export const AutoMLExperiments: React.FC = () => {
  const { activeProjectId, activeDatasetId, addToast } = useAppStore()
  const [targetCol, setTargetCol] = useState('')
  const [trials, setTrials] = useState(6)
  const [selectedExpId, setSelectedExpId] = useState<string | null>(null)

  const { data: profile } = useQuery({
    queryKey: ['dataset-profile', activeDatasetId],
    enabled: !!activeDatasetId,
    queryFn: async () => (await api.get(`/datasets/${activeDatasetId}/profile`)).data,
  })

  const { data: experiments = [], refetch } = useQuery({
    queryKey: ['experiments-list', activeProjectId],
    enabled: !!activeProjectId,
    queryFn: async () => (await api.get(`/experiments/project/${activeProjectId}`)).data,
    refetchInterval: 4000,
  })

  const { data: selectedExp } = useQuery({
    queryKey: ['experiment-detail', selectedExpId],
    enabled: !!selectedExpId,
    queryFn: async () => (await api.get(`/experiments/${selectedExpId}`)).data,
  })

  const runAutoML = useMutation({
    mutationFn: async () =>
      (
        await api.post('/experiments/start', {
          project_id: activeProjectId,
          dataset_id: activeDatasetId,
          target_column: targetCol || null,
          use_automl: true,
          optuna_trials: trials,
        })
      ).data,
    onSuccess: (res) => {
      setSelectedExpId(res.experiment_id)
      refetch()
      addToast('success', `AutoML Optuna experiment started (Job ${res.job_id.slice(0, 8)}).`)
    },
    onError: (err) => addToast('error', getApiError(err)),
  })

  if (!activeProjectId || !activeDatasetId) {
    return <EmptyState title="Select Project & Dataset" description="Choose an active project and dataset first." />
  }

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold">AutoML Experiments (Optuna)</h1>
      <Card title="Launch Bounded Hyperparameter Search" subtitle="Runs 3-fold CV TPE search within your trial budget alongside a Dummy baseline.">
        <div className="flex flex-wrap items-center gap-3 text-xs">
          <select
            value={targetCol}
            onChange={(e) => setTargetCol(e.target.value)}
            className="bg-slate-100 dark:bg-slate-900 border border-slate-700 rounded-lg px-3 py-2"
          >
            <option value="">Select Target Column</option>
            {profile?.columns
              ?.filter((c: any) => c.semantic_type !== 'identifier')
              .map((c: any) => (
                <option key={c.name} value={c.name}>{c.name} ({c.semantic_type})</option>
              ))}
          </select>
          <label className="flex items-center gap-2">
            <span>Optuna Trials:</span>
            <input
              type="number"
              min={2}
              max={30}
              value={trials}
              onChange={(e) => setTrials(Number(e.target.value))}
              className="w-16 bg-slate-900 border border-slate-700 rounded px-2 py-1.5"
            />
          </label>
          <button
            onClick={() => runAutoML.mutate()}
            disabled={!targetCol || runAutoML.isPending}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-violet-600 hover:bg-violet-500 text-white font-semibold disabled:opacity-50"
          >
            <FlaskConical size={14} /> Run AutoML
          </button>
        </div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="Experiment History" subtitle="Click any experiment to inspect its ranked leaderboard">
          <div className="space-y-2.5 text-xs">
            {experiments.map((e: any) => (
              <button
                key={e.id}
                onClick={() => setSelectedExpId(e.id)}
                className={`w-full text-left p-3 rounded-lg border transition-colors flex items-center justify-between ${
                  selectedExpId === e.id
                    ? 'border-sky-500/50 bg-sky-500/10'
                    : 'border-slate-800 bg-slate-900/60 hover:border-slate-700'
                }`}
              >
                <div>
                  <div className="font-semibold">{e.name}</div>
                  <div className="text-slate-400">Task: {e.task_type} | Metric: {e.primary_metric}</div>
                </div>
                <div className="flex items-center gap-2">
                  <Badge label={e.verification?.verification_status || 'pending'} tone={e.verification?.verification_status === 'flagged' ? 'danger' : 'info'} />
                  <Badge label={e.status} tone={e.status === 'completed' ? 'success' : 'warning'} />
                  <ChevronRight size={14} className="text-slate-500" />
                </div>
              </button>
            ))}
            {experiments.length === 0 && <p className="text-slate-400">No experiments yet.</p>}
          </div>
        </Card>

        {selectedExp && (
          <Card title={`Leaderboard: ${selectedExp.name}`} subtitle={`Primary metric: ${selectedExp.primary_metric}`}>
            <div className="space-y-2 text-xs">
              {selectedExp.models?.map((m: any) => (
                <div key={m.id} className="p-3 rounded-lg bg-slate-900 border border-slate-800">
                  <div className="flex items-center justify-between mb-1">
                    <span className="font-semibold">{m.algorithm}</span>
                    {m.id === selectedExp.best_model_id ? (
                      <Badge label="Best Selected" tone="success" />
                    ) : m.is_baseline ? (
                      <Badge label="Baseline" tone="warning" />
                    ) : null}
                  </div>
                  <pre className="text-[11px] text-slate-300 font-mono overflow-x-auto">{JSON.stringify(m.metrics)}</pre>
                </div>
              ))}
            </div>
          </Card>
        )}
      </div>
    </div>
  )
}
