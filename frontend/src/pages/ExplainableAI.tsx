import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts'
import { ArrowRight } from 'lucide-react'
import { api } from '../services/api'
import { useAppStore } from '../stores/appStore'
import { Badge, Card, EmptyState } from '../components/common/UI'

export const ExplainableAI: React.FC = () => {
  const navigate = useNavigate()
  const { activeProjectId } = useAppStore()
  const [selectedModelId, setSelectedModelId] = useState('')

  const { data: models = [] } = useQuery({
    queryKey: ['project-models', activeProjectId],
    enabled: !!activeProjectId,
    queryFn: async () => (await api.get(`/models/project/${activeProjectId}`)).data,
  })

  React.useEffect(() => {
    if (!selectedModelId && models.length > 0) {
      const candidate = models.find((m: any) => !m.is_baseline) || models[0]
      setSelectedModelId(candidate.id)
    }
  }, [models, selectedModelId])

  const { data: explainData } = useQuery({
    queryKey: ['model-explain', selectedModelId],
    enabled: !!selectedModelId,
    queryFn: async () => (await api.get(`/models/${selectedModelId}/explain`)).data,
  })

  if (!activeProjectId) {
    return <EmptyState title="No active project" description="Select a project first." />
  }

  const importance: any[] = explainData?.explainability?.feature_importance || []
  const totalImp = importance.reduce((acc, f) => acc + Math.abs(f.importance || 0), 0) || 1
  const currentModel = models.find((m: any) => m.id === selectedModelId)

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-xl font-bold">Explainable AI (SHAP & Attribution)</h1>
        <div className="flex items-center gap-2">
          {models.length > 0 && (
            <select
              value={selectedModelId}
              onChange={(e) => setSelectedModelId(e.target.value)}
              className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs"
            >
              {models.map((m: any) => (
                <option key={m.id} value={m.id}>{m.name}</option>
              ))}
            </select>
          )}
          <button
            onClick={() => navigate('/simulation')}
            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-violet-600 hover:bg-violet-500 text-white text-xs font-semibold"
          >
            Simulate What-If <ArrowRight size={13} />
          </button>
        </div>
      </div>

      {models.length === 0 ? (
        <EmptyState title="No trained models" description="Train a model in ML Laboratory first to inspect explanations." />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <Card
            className="lg:col-span-2"
            title={`Global Feature Importance (${explainData?.explainability?.method || 'loading'})`}
            subtitle={explainData?.explainability?.causation_disclaimer}
          >
            <p className="text-xs text-slate-300 mb-4">{explainData?.explainability?.plain_language_summary}</p>
            {importance.length > 0 ? (
              <div className="h-80">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={importance} layout="vertical" margin={{ left: 90 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis type="number" tick={{ fontSize: 10, fill: '#94a3b8' }} />
                    <YAxis dataKey="feature" type="category" tick={{ fontSize: 11, fill: '#e2e8f0' }} width={130} />
                    <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', fontSize: 12 }} />
                    <Bar dataKey="importance" fill="#8b5cf6" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <p className="text-xs text-slate-400">No feature importance available for this model (e.g. dummy baseline).</p>
            )}
          </Card>

          <Card title="Attribution Breakdown" subtitle={currentModel ? `${currentModel.algorithm} (${currentModel.task_type})` : ''}>
            {currentModel?.metrics && (
              <div className="mb-3 flex flex-wrap gap-1.5">
                {Object.entries(currentModel.metrics)
                  .filter(([, v]) => typeof v !== 'object')
                  .slice(0, 4)
                  .map(([k, v]) => (
                    <Badge key={k} label={`${k}: ${v}`} tone="info" />
                  ))}
              </div>
            )}
            <div className="space-y-2.5 text-xs">
              {importance.slice(0, 10).map((f) => {
                const share = Math.round((Math.abs(f.importance) / totalImp) * 100)
                return (
                  <div key={f.feature}>
                    <div className="flex justify-between mb-1">
                      <span className="truncate font-medium">{f.feature}</span>
                      <span className="text-slate-400 font-mono">{share}%</span>
                    </div>
                    <div className="h-1.5 bg-slate-800 rounded-full overflow-hidden">
                      <div className="h-full bg-violet-500" style={{ width: `${share}%` }} />
                    </div>
                  </div>
                )
              })}
            </div>
          </Card>
        </div>
      )}
    </div>
  )
}
