import React, { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, Database, History, RotateCcw, Search, Upload } from 'lucide-react'
import { api, getApiError } from '../services/api'
import { useAppStore } from '../stores/appStore'
import { Badge, Card, EmptyState } from '../components/common/UI'

export const DatasetExplorer: React.FC = () => {
  const { activeProjectId, activeDatasetId, setActiveDatasetId, addToast } = useAppStore()
  const [file, setFile] = useState<File | null>(null)
  const [dsName, setDsName] = useState('')
  const [isDragging, setIsDragging] = useState(false)
  const [showSql, setShowSql] = useState(false)
  const [sqlUrl, setSqlUrl] = useState('sqlite:///./genesis.db')
  const [sqlQuery, setSqlQuery] = useState('SELECT id, name, status, created_at FROM projects')
  const [sqlName, setSqlName] = useState('sql_dataset')
  const [rowFilter, setRowFilter] = useState('')
  const qc = useQueryClient()

  const { data: datasets = [] } = useQuery({
    queryKey: ['datasets', activeProjectId],
    enabled: !!activeProjectId,
    queryFn: async () => (await api.get(`/datasets/project/${activeProjectId}`)).data,
  })

  const { data: profile } = useQuery({
    queryKey: ['dataset-profile', activeDatasetId],
    enabled: !!activeDatasetId,
    queryFn: async () => (await api.get(`/datasets/${activeDatasetId}/profile`)).data,
  })

  const { data: preview } = useQuery({
    queryKey: ['dataset-preview', activeDatasetId],
    enabled: !!activeDatasetId,
    queryFn: async () => (await api.get(`/datasets/${activeDatasetId}/preview?limit=50`)).data,
  })

  const { data: versions = [] } = useQuery({
    queryKey: ['dataset-versions', activeDatasetId],
    enabled: !!activeDatasetId,
    queryFn: async () => (await api.get(`/datasets/${activeDatasetId}/versions`)).data,
  })

  const uploadMutation = useMutation({
    mutationFn: async () => {
      if (!file || !activeProjectId) throw new Error('Select a file and project.')
      const form = new FormData()
      form.append('project_id', activeProjectId)
      if (dsName) form.append('name', dsName)
      form.append('file', file)
      return (await api.post('/datasets/upload', form)).data
    },
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['datasets', activeProjectId] })
      qc.invalidateQueries({ queryKey: ['dashboard-summary'] })
      setActiveDatasetId(res.id)
      setFile(null)
      setDsName('')
      addToast('success', `Uploaded "${res.name}" (${res.row_count} rows, quality ${res.quality_score}/100).`)
    },
    onError: (err) => addToast('error', getApiError(err)),
  })

  const sqlImportMutation = useMutation({
    mutationFn: async () =>
      (
        await api.post('/datasets/import-sql', {
          project_id: activeProjectId,
          name: sqlName,
          connection_url: sqlUrl,
          query: sqlQuery,
        })
      ).data,
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['datasets', activeProjectId] })
      setActiveDatasetId(res.id)
      setShowSql(false)
      addToast('success', `Imported SQL dataset "${res.name}" (${res.row_count} rows).`)
    },
    onError: (err) => addToast('error', getApiError(err)),
  })

  const restoreMutation = useMutation({
    mutationFn: async (versionId: string) =>
      (await api.post(`/datasets/${activeDatasetId}/versions/${versionId}/restore`)).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['dataset-profile', activeDatasetId] })
      qc.invalidateQueries({ queryKey: ['dataset-preview', activeDatasetId] })
      qc.invalidateQueries({ queryKey: ['dataset-versions', activeDatasetId] })
      addToast('success', 'Dataset version restored.')
    },
    onError: (err) => addToast('error', getApiError(err)),
  })

  if (!activeProjectId) {
    return <EmptyState title="No active project" description="Select or create a project in Projects first." />
  }

  const filteredRows = (preview?.rows || []).filter((row: any) =>
    !rowFilter.trim()
      ? true
      : Object.values(row).some((v) => String(v ?? '').toLowerCase().includes(rowFilter.toLowerCase()))
  )

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-xl font-bold">Dataset Explorer & Data Time Machine</h1>
        <button
          onClick={() => setShowSql(!showSql)}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-700 hover:border-sky-500/40 text-xs font-medium"
        >
          <Database size={13} /> {showSql ? 'Hide Read-Only SQL Import' : 'Import via Read-Only SQL'}
        </button>
      </div>

      <Card title="Upload Dataset (CSV, XLSX, JSON, Parquet)">
        <div
          onDragOver={(e) => {
            e.preventDefault()
            setIsDragging(true)
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={(e) => {
            e.preventDefault()
            setIsDragging(false)
            if (e.dataTransfer.files?.[0]) setFile(e.dataTransfer.files[0])
          }}
          className={`rounded-xl border-2 border-dashed p-5 transition-colors ${
            isDragging ? 'border-sky-400 bg-sky-500/10' : 'border-slate-700 bg-slate-900/40'
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-3">
              <input
                type="text"
                placeholder="Dataset Name (optional)"
                value={dsName}
                onChange={(e) => setDsName(e.target.value)}
                className="rounded-lg bg-slate-900 border border-slate-700 px-3 py-2 text-xs"
              />
              <input
                type="file"
                accept=".csv,.xlsx,.xls,.json,.parquet"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="text-xs text-slate-300"
              />
            </div>
            <button
              onClick={() => uploadMutation.mutate()}
              disabled={!file || uploadMutation.isPending}
              className="inline-flex items-center gap-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white px-4 py-2 text-xs font-semibold disabled:opacity-50"
            >
              <Upload size={14} /> {uploadMutation.isPending ? 'Uploading...' : 'Upload & Profile'}
            </button>
          </div>
          {file && (
            <p className="text-[11px] text-sky-400 mt-2">
              Selected: {file.name} ({(file.size / 1024).toFixed(1)} KB)
            </p>
          )}
        </div>
      </Card>

      {showSql && (
        <Card title="Read-Only SQL Ingestion" subtitle="Strictly validates SELECT-only queries; mutations and multi-statements are blocked.">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs mb-3">
            <input
              value={sqlName}
              onChange={(e) => setSqlName(e.target.value)}
              placeholder="Dataset name"
              className="rounded-lg bg-slate-900 border border-slate-700 px-3 py-2"
            />
            <input
              value={sqlUrl}
              onChange={(e) => setSqlUrl(e.target.value)}
              placeholder="SQLAlchemy read-only URL"
              className="rounded-lg bg-slate-900 border border-slate-700 px-3 py-2"
            />
          </div>
          <textarea
            rows={2}
            value={sqlQuery}
            onChange={(e) => setSqlQuery(e.target.value)}
            className="w-full rounded-lg bg-slate-900 border border-slate-700 px-3 py-2 text-xs font-mono mb-3"
          />
          <button
            onClick={() => sqlImportMutation.mutate()}
            disabled={sqlImportMutation.isPending}
            className="px-4 py-2 rounded-lg bg-violet-600 hover:bg-violet-500 text-white text-xs font-semibold"
          >
            {sqlImportMutation.isPending ? 'Executing SELECT...' : 'Import SQL Query'}
          </button>
        </Card>
      )}

      {profile && (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            <Card title="Data Quality Score" subtitle={profile.quality_breakdown?.formula}>
              <div className="text-3xl font-bold text-sky-400">{profile.quality_score} / 100</div>
              <div className="grid grid-cols-2 gap-2 mt-3 text-xs">
                <div>Completeness: {profile.quality_breakdown?.completeness}%</div>
                <div>Uniqueness: {profile.quality_breakdown?.uniqueness}%</div>
                <div>Validity: {profile.quality_breakdown?.validity}%</div>
                <div>Consistency: {profile.quality_breakdown?.consistency}%</div>
              </div>
              {profile.quality_issues?.length > 0 && (
                <div className="mt-3 pt-2 border-t border-slate-800 space-y-1">
                  {profile.quality_issues.slice(0, 3).map((iss: string, i: number) => (
                    <div key={i} className="flex items-start gap-1.5 text-[11px] text-amber-300">
                      <AlertTriangle size={12} className="shrink-0 mt-0.5" /> <span>{iss}</span>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            <Card title="Target Candidates" subtitle="Suggested supervised learning targets">
              <div className="space-y-2">
                {profile.target_candidates?.slice(0, 5).map((tc: any) => (
                  <div key={tc.column} className="flex items-center justify-between text-xs">
                    <span className="font-medium">{tc.column}</span>
                    <Badge label={`${tc.task_type} (${Math.round(tc.confidence * 100)}%)`} tone="info" />
                  </div>
                ))}
                {!profile.target_candidates?.length && (
                  <p className="text-xs text-slate-400">No high-confidence supervised targets detected.</p>
                )}
              </div>
            </Card>

            <Card title="Data Time Machine (Versions)" action={<History size={16} className="text-slate-400" />}>
              <div className="space-y-2 max-h-44 overflow-y-auto">
                {versions.map((v: any) => (
                  <div key={v.id} className="flex items-center justify-between text-xs">
                    <div>
                      <span className="font-semibold">v{v.version_number}</span>{' '}
                      <span className="text-slate-400">{v.description}</span>
                    </div>
                    {v.is_current ? (
                      <Badge label="Current" tone="success" />
                    ) : (
                      <button
                        onClick={() => restoreMutation.mutate(v.id)}
                        className="inline-flex items-center gap-1 text-sky-400 hover:underline"
                      >
                        <RotateCcw size={12} /> Restore
                      </button>
                    )}
                  </div>
                ))}
              </div>
            </Card>
          </div>

          <Card title={`Column Schema & Statistical Profile (${profile.column_count} columns)`}>
            <div className="overflow-x-auto max-h-80">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400">
                    <th className="py-2 px-3">Column</th>
                    <th className="py-2 px-3">Semantic Type</th>
                    <th className="py-2 px-3">Missing</th>
                    <th className="py-2 px-3">Unique</th>
                    <th className="py-2 px-3">Summary Stats / Top Values</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {profile.columns?.map((c: any) => (
                    <tr key={c.name} className="hover:bg-slate-900/40">
                      <td className="py-2 px-3 font-medium">{c.name}</td>
                      <td className="py-2 px-3">
                        <Badge label={c.semantic_type} tone={c.semantic_type === 'identifier' ? 'warning' : 'info'} />
                      </td>
                      <td className="py-2 px-3">{c.missing_count} ({c.missing_pct}%)</td>
                      <td className="py-2 px-3">{c.unique_count}</td>
                      <td className="py-2 px-3 font-mono text-[11px] text-slate-400">
                        {c.stats
                          ? `min=${c.stats.min}, med=${c.stats.median}, max=${c.stats.max}, outliers=${c.stats.outlier_count}`
                          : c.top_values
                          ? c.top_values.slice(0, 3).map((tv: any) => `${tv.value}(${tv.count})`).join(', ')
                          : `dtype=${c.dtype}`}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}

      {preview && (
        <Card
          title={`Data Preview (${preview.total_rows} total rows, showing ${filteredRows.length} of ${preview.rows.length})`}
          action={
            <div className="relative">
              <Search size={13} className="absolute left-2.5 top-2 text-slate-400" />
              <input
                type="text"
                placeholder="Search rows..."
                value={rowFilter}
                onChange={(e) => setRowFilter(e.target.value)}
                className="pl-7 pr-2.5 py-1 rounded-lg bg-slate-900 border border-slate-700 text-xs"
              />
            </div>
          }
        >
          <div className="overflow-x-auto max-h-96">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400">
                  {preview.columns.map((col: string) => (
                    <th key={col} className="py-2 px-3 font-semibold whitespace-nowrap">{col}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {filteredRows.map((row: any, idx: number) => (
                  <tr key={idx} className="hover:bg-slate-50 dark:hover:bg-slate-900/50">
                    {preview.columns.map((col: string) => (
                      <td key={col} className="py-1.5 px-3 whitespace-nowrap">
                        {row[col] === null || row[col] === undefined ? (
                          <span className="text-rose-400 italic">null</span>
                        ) : (
                          String(row[col])
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  )
}
