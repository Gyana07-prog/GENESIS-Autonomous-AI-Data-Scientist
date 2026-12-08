import React, { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Sliders } from 'lucide-react'
import { api } from '../services/api'
import { useAppStore } from '../stores/appStore'
import { Badge, Card, EmptyState } from '../components/common/UI'

export const FeatureEngineering: React.FC = () => {
  const { activeDatasetId } = useAppStore()
  const [scaler, setScaler] = useState<'standard' | 'robust'>('standard')
  const [selectK, setSelectK] = useState<number>(0)
  const [pcaComponents, setPcaComponents] = useState<number>(0)
  const [excluded, setExcluded] = useState<string[]>([])

  const { data: profile } = useQuery({
    queryKey: ['dataset-profile', activeDatasetId],
    enabled: !!activeDatasetId,
    queryFn: async () => (await api.get(`/datasets/${activeDatasetId}/profile`)).data,
  })

  if (!activeDatasetId) {
    return <EmptyState title="No active dataset" description="Select a dataset in Dataset Explorer first." />
  }

  const toggleExclude = (name: string) => {
    setExcluded((prev) => (prev.includes(name) ? prev.filter((c) => c !== name) : [...prev, name]))
  }

  const activeCols = (profile?.columns || []).filter(
    (c: any) => c.semantic_type !== 'identifier' && !excluded.includes(c.name)
  )

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold">Feature Engineering & Leakage-Free Pipeline</h1>

      <Card
        title="Pipeline Configuration Preview"
        subtitle="All stateful scalers, imputers, encoders, and selectors are fit strictly inside Scikit-learn training folds."
        action={<Sliders size={16} className="text-sky-400" />}
      >
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
          <div>
            <label className="block text-slate-400 mb-1">Numeric Scaler</label>
            <select
              value={scaler}
              onChange={(e) => setScaler(e.target.value as any)}
              className="w-full rounded-lg bg-slate-900 border border-slate-700 px-3 py-2"
            >
              <option value="standard">StandardScaler (z-score)</option>
              <option value="robust">RobustScaler (median / IQR)</option>
            </select>
          </div>
          <div>
            <label className="block text-slate-400 mb-1">SelectKBest (0 = keep all)</label>
            <input
              type="number"
              min={0}
              max={100}
              value={selectK}
              onChange={(e) => setSelectK(Number(e.target.value))}
              className="w-full rounded-lg bg-slate-900 border border-slate-700 px-3 py-2"
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">PCA Components (0 = disabled)</label>
            <input
              type="number"
              min={0}
              max={50}
              value={pcaComponents}
              onChange={(e) => setPcaComponents(Number(e.target.value))}
              className="w-full rounded-lg bg-slate-900 border border-slate-700 px-3 py-2"
            />
          </div>
        </div>
        <div className="mt-4 flex flex-wrap gap-2 text-xs">
          <Badge label={`Usable columns: ${activeCols.length}`} tone="success" />
          <Badge label={`Excluded: ${excluded.length}`} tone="warning" />
          <Badge label={`Scaler: ${scaler}`} tone="info" />
          {selectK > 0 && <Badge label={`SelectKBest(k=${selectK})`} tone="info" />}
          {pcaComponents > 0 && <Badge label={`PCA(n=${pcaComponents})`} tone="info" />}
        </div>
      </Card>

      <Card title="Automated Column Role Assignment">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400">
                <th className="py-2 px-3">Include</th>
                <th className="py-2 px-3">Column</th>
                <th className="py-2 px-3">Detected Type</th>
                <th className="py-2 px-3">Unique</th>
                <th className="py-2 px-3">Missing %</th>
                <th className="py-2 px-3">Pipeline Treatment</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {profile?.columns?.map((c: any) => {
                const isId = c.semantic_type === 'identifier'
                const isExcluded = isId || excluded.includes(c.name)
                return (
                  <tr key={c.name} className={isExcluded ? 'opacity-50' : ''}>
                    <td className="py-2 px-3">
                      <input
                        type="checkbox"
                        disabled={isId}
                        checked={!isExcluded}
                        onChange={() => toggleExclude(c.name)}
                      />
                    </td>
                    <td className="py-2 px-3 font-medium">{c.name}</td>
                    <td className="py-2 px-3">
                      <Badge label={c.semantic_type} tone={isId ? 'warning' : 'info'} />
                    </td>
                    <td className="py-2 px-3">{c.unique_count}</td>
                    <td className="py-2 px-3">{c.missing_pct}%</td>
                    <td className="py-2 px-3 text-slate-400">
                      {isId
                        ? 'Auto-Excluded (Identifier)'
                        : excluded.includes(c.name)
                        ? 'Manually Excluded'
                        : c.semantic_type === 'numeric'
                        ? `Median Imputer + ${scaler === 'robust' ? 'RobustScaler' : 'StandardScaler'}`
                        : c.semantic_type === 'datetime'
                        ? 'Extract year/month/day/dayofweek'
                        : 'Mode Imputer + OneHotEncoder'}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
