import React, { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, Eye, RotateCcw, Sparkles, X } from 'lucide-react'
import { api, getApiError } from '../services/api'
import { useAppStore } from '../stores/appStore'
import { Badge, Card, EmptyState } from '../components/common/UI'

export const DataCleaning: React.FC = () => {
  const { activeDatasetId, addToast } = useAppStore()
  const qc = useQueryClient()
  const [dropDuplicates, setDropDuplicates] = useState(true)
  const [imputeStrategy, setImputeStrategy] = useState('median')
  const [clipOutliers, setClipOutliers] = useState(false)
  const [standardizeCase, setStandardizeCase] = useState('none')
  const [dropCols, setDropCols] = useState<string[]>([])
  const [previewResult, setPreviewResult] = useState<any>(null)

  const { data: profile } = useQuery({
    queryKey: ['dataset-profile', activeDatasetId],
    enabled: !!activeDatasetId,
    queryFn: async () => (await api.get(`/datasets/${activeDatasetId}/profile`)).data,
  })

  const { data: versions = [] } = useQuery({
    queryKey: ['dataset-versions', activeDatasetId],
    enabled: !!activeDatasetId,
    queryFn: async () => (await api.get(`/datasets/${activeDatasetId}/versions`)).data,
  })

  const buildOps = () => {
    const ops: any[] = []
    if (dropCols.length > 0) ops.push({ type: 'drop_columns', params: { columns: dropCols } })
    if (dropDuplicates) ops.push({ type: 'drop_duplicates' })
    if (imputeStrategy !== 'none') ops.push({ type: 'impute_missing', params: { strategy: imputeStrategy } })
    if (clipOutliers) ops.push({ type: 'clip_outliers', params: { iqr_factor: 1.5 } })
    if (standardizeCase !== 'none') ops.push({ type: 'standardize_categories', params: { case: standardizeCase } })
    return ops
  }

  const cleanMutation = useMutation({
    mutationFn: async (preview: boolean) => {
      const operations = buildOps()
      if (operations.length === 0) throw new Error('Select at least one cleaning operation.')
      return (await api.post(`/datasets/${activeDatasetId}/clean`, { operations, preview })).data
    },
    onSuccess: (res) => {
      if (res.preview) {
        setPreviewResult(res)
        addToast('info', 'Cleaning preview ready. Review and approve or reject below.')
      } else {
        setPreviewResult(null)
        setDropCols([])
        qc.invalidateQueries({ queryKey: ['dataset-profile', activeDatasetId] })
        qc.invalidateQueries({ queryKey: ['dataset-preview', activeDatasetId] })
        qc.invalidateQueries({ queryKey: ['dataset-versions', activeDatasetId] })
        addToast('success', `Saved cleaned dataset v${res.version_number} (Quality: ${res.quality_score}/100).`)
      }
    },
    onError: (err) => addToast('error', getApiError(err)),
  })

  const restoreMutation = useMutation({
    mutationFn: async (versionId: string) =>
      (await api.post(`/datasets/${activeDatasetId}/versions/${versionId}/restore`)).data,
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['dataset-profile', activeDatasetId] })
      qc.invalidateQueries({ queryKey: ['dataset-preview', activeDatasetId] })
      qc.invalidateQueries({ queryKey: ['dataset-versions', activeDatasetId] })
      addToast('info', `Restored dataset to v${res.version_number}.`)
    },
    onError: (err) => addToast('error', getApiError(err)),
  })

  const toggleDropCol = (col: string) => {
    setDropCols((prev) => (prev.includes(col) ? prev.filter((c) => c !== col) : [...prev, col]))
  }

  if (!activeDatasetId) {
    return <EmptyState title="No active dataset" description="Upload or select a dataset in Dataset Explorer first." />
  }

  const previousVersion = versions.find((v: any) => !v.is_current)

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-xl font-bold">Data Cleaning Studio</h1>
        {previousVersion && (
          <button
            onClick={() => restoreMutation.mutate(previousVersion.id)}
            disabled={restoreMutation.isPending}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-amber-500/40 text-amber-300 hover:bg-amber-500/10 text-xs font-semibold"
          >
            <RotateCcw size={13} /> Undo to v{previousVersion.version_number}
          </button>
        )}
      </div>

      <Card title="Configure Non-Destructive Cleaning Pipeline" subtitle="Original raw data is never overwritten; every apply creates a new version.">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
          <label className="flex items-center gap-2 p-3 rounded-lg border border-slate-200 dark:border-slate-800">
            <input type="checkbox" checked={dropDuplicates} onChange={(e) => setDropDuplicates(e.target.checked)} />
            <span>Drop Exact Duplicate Rows ({profile?.duplicate_rows ?? 0} detected)</span>
          </label>
          <label className="flex items-center gap-2 p-3 rounded-lg border border-slate-200 dark:border-slate-800">
            <input type="checkbox" checked={clipOutliers} onChange={(e) => setClipOutliers(e.target.checked)} />
            <span>Clip Numeric Outliers (1.5 × IQR)</span>
          </label>
          <div className="flex items-center justify-between p-3 rounded-lg border border-slate-200 dark:border-slate-800">
            <span>Standardize Categories:</span>
            <select
              value={standardizeCase}
              onChange={(e) => setStandardizeCase(e.target.value)}
              className="bg-slate-100 dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded px-2 py-1"
            >
              <option value="none">None</option>
              <option value="strip">Trim Whitespace</option>
              <option value="lower">Trim + Lowercase</option>
              <option value="title">Trim + Title Case</option>
            </select>
          </div>
          <div className="flex items-center justify-between p-3 rounded-lg border border-slate-200 dark:border-slate-800">
            <span>Missing Value Imputation ({profile?.missing_cells ?? 0} nulls):</span>
            <select
              value={imputeStrategy}
              onChange={(e) => setImputeStrategy(e.target.value)}
              className="bg-slate-100 dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded px-2 py-1"
            >
              <option value="median">Median / Mode</option>
              <option value="mean">Mean / Mode</option>
              <option value="mode">Mode</option>
              <option value="drop_rows">Drop Rows with Nulls</option>
              <option value="none">Do Not Impute</option>
            </select>
          </div>
        </div>

        {profile?.columns?.length > 0 && (
          <div className="mt-4">
            <div className="text-xs font-medium text-slate-400 mb-2">Optional: Drop Columns (e.g. identifiers or leaking features)</div>
            <div className="flex flex-wrap gap-1.5 max-h-28 overflow-y-auto">
              {profile.columns.map((c: any) => (
                <button
                  key={c.name}
                  type="button"
                  onClick={() => toggleDropCol(c.name)}
                  className={`px-2.5 py-1 rounded-full text-[11px] border ${
                    dropCols.includes(c.name)
                      ? 'bg-rose-500/20 border-rose-500 text-rose-300'
                      : 'border-slate-700 text-slate-400'
                  }`}
                >
                  {c.name}
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="flex gap-3 mt-5">
          <button
            onClick={() => cleanMutation.mutate(true)}
            disabled={cleanMutation.isPending}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-sky-500/40 text-sky-400 hover:bg-sky-500/10 text-xs font-semibold"
          >
            <Eye size={14} /> Preview Changes
          </button>
          <button
            onClick={() => cleanMutation.mutate(false)}
            disabled={cleanMutation.isPending}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold"
          >
            <Sparkles size={14} /> Apply & Create Version
          </button>
        </div>
      </Card>

      {previewResult && (
        <Card
          title="Cleaning Preview — Approve or Reject"
          action={
            <div className="flex gap-2">
              <button
                onClick={() => cleanMutation.mutate(false)}
                className="inline-flex items-center gap-1 px-3 py-1 rounded bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold"
              >
                <Check size={13} /> Approve & Save
              </button>
              <button
                onClick={() => {
                  setPreviewResult(null)
                  addToast('info', 'Cleaning preview rejected.')
                }}
                className="inline-flex items-center gap-1 px-3 py-1 rounded bg-rose-600 hover:bg-rose-500 text-white text-xs font-semibold"
              >
                <X size={13} /> Reject
              </button>
            </div>
          }
        >
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs mb-3">
            <div>Rows: {previewResult.summary.rows_before} → <strong>{previewResult.summary.rows_after}</strong></div>
            <div>Columns: {previewResult.summary.columns_before} → <strong>{previewResult.summary.columns_after}</strong></div>
            <div>Missing Cells: {previewResult.summary.missing_before} → <strong>{previewResult.summary.missing_after}</strong></div>
            <Badge label="Preview Only (Not Saved)" tone="warning" />
          </div>
          <pre className="text-xs bg-slate-900 text-slate-200 p-3 rounded-lg overflow-x-auto">
            {JSON.stringify(previewResult.summary.steps, null, 2)}
          </pre>
        </Card>
      )}
    </div>
  )
}
