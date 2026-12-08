import React, { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, LineChart, Line } from 'recharts'
import { Play, Sparkles, TrendingUp } from 'lucide-react'
import { api, getApiError } from '../services/api'
import { useAppStore } from '../stores/appStore'
import { Card, EmptyState } from '../components/common/UI'

export const EDAStudio: React.FC = () => {
  const { activeDatasetId, addToast } = useAppStore()
  const [targetCol, setTargetCol] = useState('')
  const [dateCol, setDateCol] = useState('')
  const [horizon, setHorizon] = useState(12)
  const [edaData, setEdaData] = useState<any>(null)
  const [forecastData, setForecastData] = useState<any>(null)

  const { data: profile } = useQuery({
    queryKey: ['dataset-profile', activeDatasetId],
    enabled: !!activeDatasetId,
    queryFn: async () => (await api.get(`/datasets/${activeDatasetId}/profile`)).data,
  })

  const analyzeMutation = useMutation({
    mutationFn: async () =>
      (await api.post(`/datasets/${activeDatasetId}/analyze`, { target_column: targetCol || null })).data,
    onSuccess: (res) => {
      setEdaData(res)
      addToast('success', 'Exploratory Data Analysis completed.')
    },
    onError: (err) => addToast('error', getApiError(err)),
  })

  const forecastMutation = useMutation({
    mutationFn: async () =>
      (
        await api.post('/analytics/forecast', {
          dataset_id: activeDatasetId,
          date_column: dateCol,
          target_column: targetCol,
          horizon,
        })
      ).data,
    onSuccess: (res) => {
      setForecastData(res)
      addToast('success', `Time-series forecast generated (${res.model}).`)
    },
    onError: (err) => addToast('error', getApiError(err)),
  })

  if (!activeDatasetId) {
    return <EmptyState title="No active dataset" description="Select a dataset in Dataset Explorer first." />
  }

  const heatmap = edaData?.charts?.find((ch: any) => ch.type === 'heatmap')?.data

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold">EDA Studio & Forecasting</h1>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card title="Run Automated Exploratory Data Analysis">
          <div className="flex flex-wrap items-center gap-3">
            <select
              value={targetCol}
              onChange={(e) => setTargetCol(e.target.value)}
              className="bg-slate-100 dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded-lg px-3 py-2 text-xs"
            >
              <option value="">Optional Target Column</option>
              {profile?.columns?.map((c: any) => (
                <option key={c.name} value={c.name}>{c.name}</option>
              ))}
            </select>
            <button
              onClick={() => analyzeMutation.mutate()}
              disabled={analyzeMutation.isPending}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold"
            >
              <Play size={14} /> {analyzeMutation.isPending ? 'Analyzing...' : 'Run EDA'}
            </button>
          </div>
        </Card>

        <Card title="Time-Series Forecasting Engine" subtitle="Requires a datetime column and numeric target column.">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <select
              value={dateCol}
              onChange={(e) => setDateCol(e.target.value)}
              className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-2"
            >
              <option value="">Date Column</option>
              {profile?.columns?.map((c: any) => (
                <option key={c.name} value={c.name}>{c.name}</option>
              ))}
            </select>
            <input
              type="number"
              min={1}
              max={60}
              value={horizon}
              onChange={(e) => setHorizon(Number(e.target.value))}
              className="w-16 bg-slate-900 border border-slate-700 rounded-lg px-2 py-2"
              title="Horizon"
            />
            <button
              onClick={() => forecastMutation.mutate()}
              disabled={!dateCol || !targetCol || forecastMutation.isPending}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-violet-600 hover:bg-violet-500 text-white font-semibold disabled:opacity-50"
            >
              <TrendingUp size={14} /> Forecast
            </button>
          </div>
        </Card>
      </div>

      {forecastData && (
        <Card title={`Forecast (${forecastData.model})`} subtitle={`MAE: ${forecastData.metrics.mae} vs Baseline MAE: ${forecastData.metrics.baseline_mae}`}>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={forecastData.forecast}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="timestamp" tick={{ fontSize: 9, fill: '#94a3b8' }} />
                <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', fontSize: 12 }} />
                <Line type="monotone" dataKey="forecast" stroke="#8b5cf6" strokeWidth={2} />
                <Line type="monotone" dataKey="upper_95" stroke="#475569" strokeDasharray="3 3" dot={false} />
                <Line type="monotone" dataKey="lower_95" stroke="#475569" strokeDasharray="3 3" dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      )}

      {edaData && (
        <>
          {edaData.target_insights?.length > 0 && (
            <Card title="Target Relationship Insights" action={<Sparkles size={15} className="text-sky-400" />}>
              <ul className="space-y-1.5 text-xs text-slate-300 list-disc pl-4">
                {edaData.target_insights.map((ins: string, idx: number) => (
                  <li key={idx}>{ins}</li>
                ))}
              </ul>
            </Card>
          )}

          {heatmap && heatmap.columns?.length > 0 && (
            <Card title="Numeric Correlation Heatmap">
              <div className="overflow-x-auto">
                <table className="text-[11px] border-collapse">
                  <thead>
                    <tr>
                      <th className="p-2" />
                      {heatmap.columns.map((c: string) => (
                        <th key={c} className="p-2 text-slate-400 font-medium">{c}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {heatmap.columns.map((rowName: string, rIdx: number) => (
                      <tr key={rowName}>
                        <td className="p-2 font-medium text-slate-300 whitespace-nowrap">{rowName}</td>
                        {heatmap.values[rIdx].map((val: number, cIdx: number) => {
                          const intensity = Math.min(0.85, Math.abs(val) * 0.85)
                          const bg = val >= 0 ? `rgba(14, 165, 233, ${intensity})` : `rgba(244, 63, 94, ${intensity})`
                          return (
                            <td key={cIdx} style={{ backgroundColor: bg }} className="p-2 text-center font-mono text-white border border-slate-900">
                              {val.toFixed(2)}
                            </td>
                          )
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}

          {edaData.top_correlations?.length > 0 && (
            <Card title="Top Numeric Correlations">
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2 text-xs">
                {edaData.top_correlations.map((c: any, i: number) => (
                  <div key={i} className="p-2.5 rounded-lg bg-slate-100 dark:bg-slate-900 flex justify-between">
                    <span>{c.col_a} ↔ {c.col_b}</span>
                    <strong className="text-sky-400">{c.correlation}</strong>
                  </div>
                ))}
              </div>
            </Card>
          )}

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {edaData.charts
              ?.filter((ch: any) => ch.type === 'histogram' || ch.type === 'bar')
              .map((ch: any) => {
                const chartRows =
                  ch.type === 'histogram'
                    ? ch.counts.map((cnt: number, idx: number) => ({
                        label: `${ch.bins[idx]}`,
                        value: cnt,
                      }))
                    : ch.labels.map((lbl: string, idx: number) => ({
                        label: lbl,
                        value: ch.values[idx],
                      }))
                return (
                  <Card key={ch.id} title={ch.title}>
                    <div className="h-56">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={chartRows}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                          <XAxis dataKey="label" tick={{ fontSize: 10, fill: '#94a3b8' }} />
                          <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} />
                          <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', fontSize: 12 }} />
                          <Bar dataKey="value" fill="#0ea5e9" radius={[4, 4, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </Card>
                )
              })}
          </div>
        </>
      )}
    </div>
  )
}
