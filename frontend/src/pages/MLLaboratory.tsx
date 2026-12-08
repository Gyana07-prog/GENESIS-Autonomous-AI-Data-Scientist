import React, { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts'
import { Play, ShieldAlert, ShieldCheck, XCircle } from 'lucide-react'
import { api, getApiError } from '../services/api'
import { useAppStore } from '../stores/appStore'
import { Badge, Card, EmptyState } from '../components/common/UI'

const ALGOS_BY_TASK: Record<string, string[]> = {
  classification: ['logistic_regression', 'decision_tree', 'random_forest', 'xgboost', 'knn', 'naive_bayes', 'svm'],
  regression: ['linear_regression', 'ridge', 'lasso', 'decision_tree', 'random_forest', 'xgboost', 'knn', 'svr'],
  clustering: ['kmeans', 'dbscan'],
}

export const MLLaboratory: React.FC = () => {
  const { activeProjectId, activeDatasetId, addToast } = useAppStore()
  const [targetCol, setTargetCol] = useState('')
  const [taskOverride, setTaskOverride] = useState<string>('')
  const [selectedAlgos, setSelectedAlgos] = useState<string[]>(['kmeans', 'dbscan'])
  const [activeJobId, setActiveJobId] = useState<string | null>(null)
  const [activeExpId, setActiveExpId] = useState<string | null>(null)

  const { data: profile } = useQuery({
    queryKey: ['dataset-profile', activeDatasetId],
    enabled: !!activeDatasetId,
    queryFn: async () => (await api.get(`/datasets/${activeDatasetId}/profile`)).data,
  })

  const inferredTask = React.useMemo(() => {
    if (taskOverride) return taskOverride
    if (!targetCol) return 'clustering'
    const colInfo = profile?.columns?.find((c: any) => c.name === targetCol)
    if (!colInfo) return 'classification'
    if (colInfo.semantic_type === 'numeric' && colInfo.unique_count > 15) return 'regression'
    return 'classification'
  }, [targetCol, taskOverride, profile])

  React.useEffect(() => {
    if (inferredTask === 'regression') setSelectedAlgos(['ridge', 'random_forest', 'xgboost'])
    else if (inferredTask === 'classification') setSelectedAlgos(['logistic_regression', 'random_forest', 'xgboost'])
    else setSelectedAlgos(['kmeans', 'dbscan'])
  }, [inferredTask])

  const { data: jobStatus } = useQuery({
    queryKey: ['job-status', activeJobId],
    enabled: !!activeJobId,
    queryFn: async () => (await api.get(`/jobs/${activeJobId}`)).data,
    refetchInterval: (q) =>
      q.state.data?.status === 'completed' || q.state.data?.status === 'failed' || q.state.data?.status === 'cancelled'
        ? false
        : 1000,
  })

  const { data: experiment } = useQuery({
    queryKey: ['experiment', activeExpId, jobStatus?.status],
    enabled: !!activeExpId && jobStatus?.status === 'completed',
    queryFn: async () => (await api.get(`/experiments/${activeExpId}`)).data,
  })

  const trainMutation = useMutation({
    mutationFn: async () =>
      (
        await api.post('/training/start', {
          project_id: activeProjectId,
          dataset_id: activeDatasetId,
          target_column: targetCol || null,
          task_type: taskOverride || null,
          algorithms: selectedAlgos,
          use_automl: false,
        })
      ).data,
    onSuccess: (res) => {
      setActiveJobId(res.job_id)
      setActiveExpId(res.experiment_id)
      addToast('info', `Training job started (${res.task_type}).`)
    },
    onError: (err) => addToast('error', getApiError(err)),
  })

  const cancelMutation = useMutation({
    mutationFn: async (jobId: string) => (await api.post(`/jobs/${jobId}/cancel`)).data,
    onSuccess: () => addToast('info', 'Cancellation requested.'),
  })

  const toggleAlgo = (algo: string) => {
    setSelectedAlgos((prev) => (prev.includes(algo) ? prev.filter((a) => a !== algo) : [...prev, algo]))
  }

  if (!activeProjectId || !activeDatasetId) {
    return <EmptyState title="Select Project & Dataset" description="Choose an active project and dataset first." />
  }

  const algoOptions = ALGOS_BY_TASK[inferredTask] || ALGOS_BY_TASK.classification
  const chartData =
    experiment?.models?.map((m: any) => ({
      algorithm: m.algorithm,
      score: Number(m.metrics?.[experiment.primary_metric] ?? 0),
    })) || []
  const bestModel = experiment?.models?.find((m: any) => m.id === experiment.best_model_id)
  const confMatrix: number[][] | undefined = bestModel?.metrics?.confusion_matrix

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold">ML Laboratory</h1>

      <Card title="Configure Model Training" subtitle="Always includes an automatic Dummy baseline and independent Verification Agent checks.">
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-3 text-xs">
            <select
              value={targetCol}
              onChange={(e) => {
                setTargetCol(e.target.value)
                setTaskOverride('')
              }}
              className="bg-slate-100 dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded-lg px-3 py-2"
            >
              <option value="">-- Clustering (No Target) or Select Target --</option>
              {profile?.columns
                ?.filter((c: any) => c.semantic_type !== 'identifier')
                .map((c: any) => (
                  <option key={c.name} value={c.name}>
                    {c.name} ({c.semantic_type}, {c.unique_count} unique)
                  </option>
                ))}
            </select>

            <select
              value={inferredTask}
              onChange={(e) => setTaskOverride(e.target.value)}
              className="bg-slate-100 dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded-lg px-3 py-2"
            >
              <option value="classification">Classification</option>
              <option value="regression">Regression</option>
              <option value="clustering">Clustering</option>
            </select>

            <button
              onClick={() => trainMutation.mutate()}
              disabled={trainMutation.isPending || selectedAlgos.length === 0}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-semibold disabled:opacity-50"
            >
              <Play size={14} /> Start Training
            </button>
          </div>

          <div className="flex flex-wrap gap-2">
            {algoOptions.map((a) => (
              <button
                key={a}
                type="button"
                onClick={() => toggleAlgo(a)}
                className={`px-3 py-1 rounded-full text-xs border ${
                  selectedAlgos.includes(a)
                    ? 'bg-sky-500/20 border-sky-500 text-sky-300'
                    : 'border-slate-700 text-slate-400'
                }`}
              >
                {a}
              </button>
            ))}
          </div>
        </div>
      </Card>

      {jobStatus && (
        <Card title="Background Job Progress">
          <div className="flex items-center justify-between text-xs mb-2">
            <span>{jobStatus.message}</span>
            <div className="flex items-center gap-2">
              <Badge
                label={`${jobStatus.status} (${jobStatus.progress}%)`}
                tone={jobStatus.status === 'failed' ? 'danger' : jobStatus.status === 'completed' ? 'success' : 'info'}
              />
              {(jobStatus.status === 'queued' || jobStatus.status === 'running') && (
                <button
                  onClick={() => cancelMutation.mutate(jobStatus.id)}
                  className="inline-flex items-center gap-1 text-rose-400 hover:underline"
                >
                  <XCircle size={13} /> Cancel
                </button>
              )}
            </div>
          </div>
          <div className="w-full h-2 bg-slate-800 rounded-full overflow-hidden">
            <div className={`h-full transition-all ${jobStatus.status === 'failed' ? 'bg-rose-500' : 'bg-sky-500'}`} style={{ width: `${jobStatus.progress}%` }} />
          </div>
          {jobStatus.error_message && (
            <div className="mt-3 p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300">
              {jobStatus.error_message}
            </div>
          )}
        </Card>
      )}

      {experiment && (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card title={`Leaderboard (${experiment.primary_metric})`} subtitle={`Task: ${experiment.task_type}`}>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="algorithm" tick={{ fontSize: 10, fill: '#94a3b8' }} />
                    <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} />
                    <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', fontSize: 12 }} />
                    <Bar dataKey="score" fill="#0ea5e9" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            {confMatrix && confMatrix.length <= 8 ? (
              <Card title={`Confusion Matrix (${bestModel?.algorithm})`} subtitle="Rows = Actual, Columns = Predicted">
                <div className="overflow-x-auto">
                  <table className="text-xs border-collapse mx-auto">
                    <tbody>
                      {confMatrix.map((row, r) => (
                        <tr key={r}>
                          {row.map((cell, c) => (
                            <td
                              key={c}
                              className={`w-12 h-10 text-center font-mono border border-slate-800 ${
                                r === c ? 'bg-sky-500/25 text-sky-200 font-bold' : 'bg-slate-900/60 text-slate-400'
                              }`}
                            >
                              {cell}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            ) : (
              <Card title={`Model Comparison — ${experiment.name}`}>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-800 text-slate-400">
                        <th className="py-2 px-3">Algorithm</th>
                        <th className="py-2 px-3">Role</th>
                        <th className="py-2 px-3">Test Metrics</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800">
                      {experiment.models.map((m: any) => (
                        <tr key={m.id}>
                          <td className="py-2 px-3 font-semibold">{m.algorithm}</td>
                          <td className="py-2 px-3">
                            {m.id === experiment.best_model_id ? (
                              <Badge label="Best" tone="success" />
                            ) : m.is_baseline ? (
                              <Badge label="Baseline" tone="warning" />
                            ) : (
                              <Badge label="Candidate" tone="info" />
                            )}
                          </td>
                          <td className="py-2 px-3 font-mono text-[11px]">{JSON.stringify(m.metrics)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            )}
          </div>

          <Card
            title="Independent Verification Agent Report"
            subtitle={experiment.verification?.disclaimer}
            action={
              experiment.verification?.verification_status === 'passed' ? (
                <ShieldCheck className="text-emerald-400" size={18} />
              ) : (
                <ShieldAlert className="text-amber-400" size={18} />
              )
            }
          >
            <div className="space-y-2 text-xs">
              {experiment.verification?.findings?.map((f: any, idx: number) => (
                <div key={idx} className="p-3 rounded-lg bg-slate-900 border border-slate-800">
                  <div className="flex items-center gap-2 mb-1">
                    <Badge label={f.severity} tone={f.severity === 'critical' ? 'danger' : f.severity === 'warning' ? 'warning' : 'info'} />
                    <span className="font-semibold">{f.check}</span>
                  </div>
                  <p className="text-slate-300">{f.message}</p>
                  <p className="text-slate-400 mt-1">Recommendation: {f.recommendation}</p>
                </div>
              ))}
            </div>
          </Card>
        </>
      )}
    </div>
  )
}
