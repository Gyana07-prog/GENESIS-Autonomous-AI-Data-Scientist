import React, { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Download, Eye, FilePlus } from 'lucide-react'
import { api, getApiError } from '../services/api'
import { useAppStore } from '../stores/appStore'
import { Badge, Card, EmptyState } from '../components/common/UI'

export const Reports: React.FC = () => {
  const { activeProjectId, token, addToast } = useAppStore()
  const [format, setFormat] = useState<'html' | 'pdf' | 'xlsx'>('html')
  const [reportType, setReportType] = useState('executive_summary')
  const [previewHtml, setPreviewHtml] = useState<string | null>(null)

  const { data: reports = [], refetch } = useQuery({
    queryKey: ['reports', activeProjectId],
    enabled: !!activeProjectId,
    queryFn: async () => (await api.get(`/reports/project/${activeProjectId}`)).data,
  })

  const genMutation = useMutation({
    mutationFn: async () =>
      (await api.post('/reports/generate', { project_id: activeProjectId, format, report_type: reportType })).data,
    onSuccess: () => {
      refetch()
      addToast('success', 'Report generated successfully.')
    },
    onError: (err) => addToast('error', getApiError(err)),
  })

  const handleDownload = async (reportId: string, fmt: string) => {
    const res = await fetch(`/api/v1/reports/${reportId}/download`, {
      headers: { Authorization: `Bearer ${token}` },
    })
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `genesis_report_${reportId.slice(0, 8)}.${fmt}`
    a.click()
    URL.revokeObjectURL(url)
  }

  const handlePreviewHtml = async (reportId: string) => {
    const res = await fetch(`/api/v1/reports/${reportId}/download`, {
      headers: { Authorization: `Bearer ${token}` },
    })
    setPreviewHtml(await res.text())
  }

  if (!activeProjectId) {
    return <EmptyState title="No active project" description="Select a project first." />
  }

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold">Reports & Model Cards</h1>

      <Card title="Generate Downloadable Report">
        <div className="flex flex-wrap items-center gap-3 text-xs">
          <select
            value={reportType}
            onChange={(e) => setReportType(e.target.value)}
            className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-2"
          >
            <option value="executive_summary">Executive Summary</option>
            <option value="ml_evaluation">ML Evaluation & Model Card</option>
            <option value="data_profiling">Data Profiling Report</option>
          </select>
          <select
            value={format}
            onChange={(e) => setFormat(e.target.value as any)}
            className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-2"
          >
            <option value="html">HTML</option>
            <option value="pdf">PDF</option>
            <option value="xlsx">Excel (.xlsx)</option>
          </select>
          <button
            onClick={() => genMutation.mutate()}
            disabled={genMutation.isPending}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-semibold"
          >
            <FilePlus size={14} /> Generate Report
          </button>
        </div>
      </Card>

      <Card title="Generated Reports">
        <div className="space-y-2 text-xs">
          {reports.map((r: any) => (
            <div key={r.id} className="p-3 rounded-lg bg-slate-900 border border-slate-800 flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="font-semibold">{r.title}</div>
                <div className="text-slate-400">{new Date(r.created_at).toLocaleString()}</div>
              </div>
              <div className="flex items-center gap-2">
                <Badge label={r.format.toUpperCase()} tone="info" />
                {r.format === 'html' && (
                  <button
                    onClick={() => handlePreviewHtml(r.id)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-slate-800 hover:bg-violet-600 text-white"
                  >
                    <Eye size={13} /> Preview
                  </button>
                )}
                <button
                  onClick={() => handleDownload(r.id, r.format)}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-slate-800 hover:bg-sky-600 text-white"
                >
                  <Download size={13} /> Download
                </button>
              </div>
            </div>
          ))}
        </div>
      </Card>

      {previewHtml && (
        <Card
          title="HTML Report Preview"
          action={
            <button onClick={() => setPreviewHtml(null)} className="text-xs text-slate-400 hover:text-white">
              Close Preview
            </button>
          }
        >
          <iframe title="GENESIS Report Preview" srcDoc={previewHtml} className="w-full h-96 rounded-lg bg-white border border-slate-700" />
        </Card>
      )}
    </div>
  )
}
