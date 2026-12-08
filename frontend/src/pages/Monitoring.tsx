import React, { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Activity, AlertTriangle } from 'lucide-react'
import { api, getApiError } from '../services/api'
import { useAppStore } from '../stores/appStore'
import { Badge, Card, EmptyState } from '../components/common/UI'

export const Monitoring: React.FC = () => {
  const { activeProjectId, activeDatasetId, addToast } = useAppStore()
  const [selectedModelId, setSelectedModelId] = useState('')
  const [anomalyResult, setAnomalyResult] = useState<any>(null)

  const { data: models = [] } = useQuery({
    queryKey: ['project-models', activeProjectId],
    enabled: !!activeProjectId,
    queryFn: async () => (await api.get(`/models/project/${activeProjectId}`)).data,
  })

  React.useEffect(() => {
    if (!selectedModelId && models.length > 0) setSelectedModelId(models[0].id)
  }, [models, selectedModelId])

  const { data: mon, refetch } = useQuery({
    queryKey: ['monitoring', selectedModelId],
    enabled: !!selectedModelId,
    queryFn: async () => (await api.get(`/monitoring/${selectedModelId}`)).data,
    refetchInterval: 5000,
  })

  const driftMutation = useMutation({
    mutationFn: async () => {
      if (!activeDatasetId) throw new Error('Select an active dataset first.')
      const prev = (await api.get(`/datasets/${activeDatasetId}/preview?limit=30`)).data
      return (await api.post(`/monitoring/${selectedModelId}/drift`, { current_records: prev.rows })).data
    },
    onSuccess: (res) => {
      refetch()
      addToast('info', `Drift check completed: ${res.overall_status} (${res.drifted_count} drifted features).`)
    },
    onError: (err) => addToast('error', getApiError(err)),
  })

  const anomalyMutation = useMutation({
    mutationFn: async () => {
      if (!activeDatasetId) throw new Error('Select an active dataset first.')
      return (await api.post('/analytics/anomalies', { dataset_id: activeDatasetId, contamination: 0.05 })).data
    },
    onSuccess: (res) => {
      setAnomalyResult(res)
      addToast('success', `Detected ${res.anomaly_count} anomalous records (${res.anomaly_pct}%).`)
    },
    onError: (err) => addToast('error', getApiError(err)),
  })

  if (!activeProjectId || models.length === 0) {
    return <EmptyState title="No models to monitor" description="Train a model first to view telemetry and drift alerts." />
  }

  const latestFeatureReports = mon?.events?.[0]?.details?.feature_reports || []

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-xl font-bold">Model Monitoring, Drift & Anomaly Detection</h1>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={selectedModelId}
            onChange={(e) => setSelectedModelId(e.target.value)}
            className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs"
          >
            {models.map((m: any) => (
              <option key={m.id} value={m.id}>{m.name}</option>
            ))}
          </select>
          <button
            onClick={() => driftMutation.mutate()}
            disabled={driftMutation.isPending}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold"
          >
            <Activity size={13} /> Run Drift Check
          </button>
          <button
            onClick={() => anomalyMutation.mutate()}
            disabled={anomalyMutation.isPending}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-amber-600 hover:bg-amber-500 text-white text-xs font-semibold"
          >
            <AlertTriangle size={13} /> Detect Anomalies
          </button>
        </div>
      </div>

      {mon && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <Card title="Total Predictions">
            <div className="text-2xl font-bold text-sky-400">{mon.total_predictions}</div>
          </Card>
          <Card title="Average Latency">
            <div className="text-2xl font-bold text-emerald-400">{mon.avg_latency_ms} ms</div>
          </Card>
          <Card title="Deployment State">
            <Badge label={mon.is_deployed ? 'Production Active' : 'Staging'} tone={mon.is_deployed ? 'success' : 'warning'} />
          </Card>
        </div>
      )}

      {latestFeatureReports.length > 0 && (
        <Card title="Latest Feature Drift Breakdown (KS-Test & PSI)">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2 px-3">Feature</th>
                  <th className="py-2 px-3">KS Statistic</th>
                  <th className="py-2 px-3">p-value</th>
                  <th className="py-2 px-3">PSI</th>
                  <th className="py-2 px-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {latestFeatureReports.map((fr: any) => (
                  <tr key={fr.feature}>
                    <td className="py-2 px-3 font-medium">{fr.feature}</td>
                    <td className="py-2 px-3 font-mono">{fr.ks_statistic}</td>
                    <td className="py-2 px-3 font-mono">{fr.p_value}</td>
                    <td className="py-2 px-3 font-mono">{fr.psi}</td>
                    <td className="py-2 px-3">
                      <Badge label={fr.drifted ? 'Drifted' : 'Stable'} tone={fr.drifted ? 'danger' : 'success'} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {anomalyResult && (
        <Card title={`IsolationForest Anomaly Detection (${anomalyResult.anomaly_count} flagged / ${anomalyResult.total_rows} rows)`}>
          <pre className="text-[11px] bg-slate-900 p-3 rounded-lg text-amber-200 overflow-x-auto max-h-48">
            {JSON.stringify(anomalyResult.sample_anomalies?.slice(0, 5), null, 2)}
          </pre>
        </Card>
      )}

      <Card title="Drift & Monitoring Events">
        {mon?.events?.length ? (
          <div className="space-y-2 text-xs">
            {mon.events.map((ev: any) => (
              <div key={ev.id} className="p-3 rounded-lg bg-slate-900 border border-slate-800 flex items-center justify-between">
                <div>
                  <span className="font-semibold">{ev.event_type}</span>
                  <span className="text-slate-400 ml-2">Drifted features: {ev.details?.drifted_count ?? 0}</span>
                </div>
                <Badge label={ev.severity} tone={ev.severity === 'critical' ? 'danger' : ev.severity === 'warning' ? 'warning' : 'success'} />
              </div>
            ))}
          </div>
        ) : (
          <p className="text-xs text-slate-400">No drift events recorded yet. Click "Run Drift Check" above to evaluate feature distributions.</p>
        )}
      </Card>
    </div>
  )
}
