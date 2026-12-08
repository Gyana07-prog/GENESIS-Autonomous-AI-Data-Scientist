import React, { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Play, Rocket } from 'lucide-react'
import { api, getApiError } from '../services/api'
import { useAppStore } from '../stores/appStore'
import { Badge, Card, EmptyState } from '../components/common/UI'

export const ModelRegistry: React.FC = () => {
  const { activeProjectId, addToast } = useAppStore()
  const qc = useQueryClient()
  const [testingModelId, setTestingModelId] = useState<string | null>(null)
  const [jsonInput, setJsonInput] = useState('[{}]')
  const [predOutput, setPredOutput] = useState<any>(null)

  const { data: models = [] } = useQuery({
    queryKey: ['project-models', activeProjectId],
    enabled: !!activeProjectId,
    queryFn: async () => (await api.get(`/models/project/${activeProjectId}`)).data,
  })

  const deployMutation = useMutation({
    mutationFn: async (modelId: string) => (await api.post(`/models/${modelId}/deploy`)).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['project-models', activeProjectId] })
      addToast('success', 'Model promoted to production deployment.')
    },
    onError: (err) => addToast('error', getApiError(err)),
  })

  const predictMutation = useMutation({
    mutationFn: async (modelId: string) => {
      const parsed = JSON.parse(jsonInput)
      const records = Array.isArray(parsed) ? parsed : [parsed]
      return (await api.post(`/models/${modelId}/predict`, { records, is_simulation: false })).data
    },
    onSuccess: (res) => {
      setPredOutput(res)
      addToast('success', `Prediction returned in ${res.latency_ms} ms.`)
    },
    onError: (err) => addToast('error', getApiError(err)),
  })

  if (!activeProjectId) {
    return <EmptyState title="No active project" description="Select a project first." />
  }

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold">Model Registry & Prediction APIs</h1>
      {models.length === 0 ? (
        <EmptyState title="Registry empty" description="Train models in ML Laboratory to register them here." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {models.map((m: any) => (
            <Card
              key={m.id}
              title={m.name}
              subtitle={`Algorithm: ${m.algorithm} | Task: ${m.task_type} | Features: ${m.feature_columns?.length ?? 0}`}
              action={<Badge label={m.is_deployed ? 'production' : m.stage} tone={m.is_deployed ? 'success' : 'info'} />}
            >
              <pre className="text-[11px] bg-slate-900 p-2.5 rounded-lg text-slate-300 overflow-x-auto mb-3">
                {JSON.stringify(m.metrics, null, 2)}
              </pre>
              <div className="flex flex-wrap gap-2">
                {!m.is_deployed && (
                  <button
                    onClick={() => deployMutation.mutate(m.id)}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold"
                  >
                    <Rocket size={13} /> Promote to Production
                  </button>
                )}
                <button
                  onClick={() => {
                    setTestingModelId(m.id)
                    setPredOutput(null)
                    const template: Record<string, string> = {}
                    for (const col of (m.feature_columns || []).slice(0, 5)) template[col] = ''
                    setJsonInput(JSON.stringify([template], null, 2))
                  }}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-sky-500/40 text-sky-400 hover:bg-sky-500/10 text-xs font-semibold"
                >
                  <Play size={13} /> Test Prediction API
                </button>
              </div>
            </Card>
          ))}
        </div>
      )}

      {testingModelId && (
        <Card title="REST Prediction Endpoint Tester" subtitle={`POST /api/v1/models/${testingModelId}/predict`}>
          <textarea
            rows={5}
            value={jsonInput}
            onChange={(e) => setJsonInput(e.target.value)}
            className="w-full rounded-lg bg-slate-900 border border-slate-700 p-3 text-xs font-mono mb-3"
          />
          <button
            onClick={() => predictMutation.mutate(testingModelId)}
            disabled={predictMutation.isPending}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold"
          >
            <Play size={13} /> Send Prediction Request
          </button>
          {predOutput && (
            <pre className="mt-3 text-xs bg-slate-900 p-3 rounded-lg text-emerald-300 overflow-x-auto">
              {JSON.stringify(predOutput, null, 2)}
            </pre>
          )}
        </Card>
      )}
    </div>
  )
}
