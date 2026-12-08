import React, { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts'
import { Cpu, RotateCcw } from 'lucide-react'
import { api, getApiError } from '../services/api'
import { useAppStore } from '../stores/appStore'
import { Card, EmptyState } from '../components/common/UI'

export const Simulation: React.FC = () => {
  const { activeProjectId, activeDatasetId, addToast } = useAppStore()
  const [selectedModelId, setSelectedModelId] = useState('')
  const [formValues, setFormValues] = useState<Record<string, string>>({})
  const [simResult, setSimResult] = useState<any>(null)

  const { data: models = [] } = useQuery({
    queryKey: ['project-models', activeProjectId],
    enabled: !!activeProjectId,
    queryFn: async () => (await api.get(`/models/project/${activeProjectId}`)).data,
  })

  const { data: preview } = useQuery({
    queryKey: ['dataset-preview-sim', activeDatasetId],
    enabled: !!activeDatasetId,
    queryFn: async () => (await api.get(`/datasets/${activeDatasetId}/preview?limit=1`)).data,
  })

  const currentModel = models.find((m: any) => m.id === selectedModelId) || models[0]

  React.useEffect(() => {
    if (!selectedModelId && models.length > 0) {
      setSelectedModelId((models.find((m: any) => !m.is_baseline) || models[0]).id)
    }
  }, [models, selectedModelId])

  const prefillFromSample = React.useCallback(() => {
    const sample = preview?.rows?.[0]
    if (!sample || !currentModel?.feature_columns) return
    const next: Record<string, string> = {}
    for (const col of currentModel.feature_columns) {
      next[col] = sample[col] !== null && sample[col] !== undefined ? String(sample[col]) : ''
    }
    setFormValues(next)
  }, [preview, currentModel])

  React.useEffect(() => {
    if (Object.keys(formValues).length === 0 && preview?.rows?.[0] && currentModel) {
      prefillFromSample()
    }
  }, [preview, currentModel, formValues, prefillFromSample])

  const simMutation = useMutation({
    mutationFn: async () => {
      const record: Record<string, any> = {}
      for (const col of currentModel?.feature_columns || []) {
        const raw = formValues[col] ?? ''
        const num = Number(raw)
        record[col] = raw !== '' && !Number.isNaN(num) ? num : raw || null
      }
      return (await api.post(`/models/${currentModel.id}/predict`, { records: [record], is_simulation: true })).data
    },
    onSuccess: (res) => {
      setSimResult(res)
      addToast('success', 'What-If simulation completed.')
    },
    onError: (err) => addToast('error', getApiError(err)),
  })

  if (!activeProjectId || models.length === 0) {
    return <EmptyState title="No models available" description="Train a model in ML Laboratory to run What-If simulations." />
  }

  const firstPred = simResult?.predictions?.[0]
  const probData = firstPred?.probabilities
    ? Object.entries(firstPred.probabilities).map(([label, prob]) => ({ label, probability: Number(prob) }))
    : []

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-xl font-bold">What-If Simulation Studio</h1>
        <div className="flex items-center gap-2">
          <select
            value={currentModel?.id || ''}
            onChange={(e) => setSelectedModelId(e.target.value)}
            className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs"
          >
            {models.map((m: any) => (
              <option key={m.id} value={m.id}>{m.name}</option>
            ))}
          </select>
          <button
            onClick={prefillFromSample}
            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-700 text-xs hover:border-sky-500/40"
          >
            <RotateCcw size={12} /> Load Sample Row
          </button>
        </div>
      </div>

      <Card title="Modify Input Assumptions" subtitle="Results are hypothetical model estimates, not guaranteed future outcomes or causal conclusions.">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs max-h-80 overflow-y-auto pr-1">
          {currentModel?.feature_columns?.map((col: string) => (
            <div key={col}>
              <label className="block text-slate-400 mb-1 truncate" title={col}>{col}</label>
              <input
                type="text"
                value={formValues[col] ?? ''}
                onChange={(e) => setFormValues({ ...formValues, [col]: e.target.value })}
                placeholder="Enter value"
                className="w-full rounded-lg bg-slate-900 border border-slate-700 px-3 py-1.5"
              />
            </div>
          ))}
        </div>
        <button
          onClick={() => simMutation.mutate()}
          disabled={simMutation.isPending}
          className="mt-4 inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-violet-600 hover:bg-violet-500 text-white text-xs font-semibold"
        >
          <Cpu size={14} /> Run Hypothetical Simulation
        </button>
      </Card>

      {simResult && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <Card title="Hypothetical Prediction Output" subtitle={simResult.disclaimer}>
            <div className="text-2xl font-bold text-emerald-400 mb-2">
              {String(firstPred?.prediction ?? 'N/A')}
            </div>
            <div className="text-xs text-slate-400 mb-3">Inference latency: {simResult.latency_ms} ms</div>
            <pre className="text-xs bg-slate-900 p-3 rounded-lg text-slate-200 overflow-x-auto">
              {JSON.stringify(simResult.predictions, null, 2)}
            </pre>
          </Card>

          {probData.length > 0 && (
            <Card title="Class Probability Distribution">
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={probData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="label" tick={{ fontSize: 10, fill: '#94a3b8' }} />
                    <YAxis domain={[0, 1]} tick={{ fontSize: 10, fill: '#94a3b8' }} />
                    <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', fontSize: 12 }} />
                    <Bar dataKey="probability" fill="#8b5cf6" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          )}
        </div>
      )}
    </div>
  )
}
