import React, { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Bot, Check, Clock, Play, X } from 'lucide-react'
import { api, getApiError } from '../services/api'
import { useAppStore } from '../stores/appStore'
import { Badge, Card, EmptyState } from '../components/common/UI'

export const AgentCenter: React.FC = () => {
  const { activeProjectId, activeDatasetId, addToast } = useAppStore()
  const [objective, setObjective] = useState('Analyze dataset, train & verify models, and debate findings.')
  const [targetColumn, setTargetColumn] = useState('')
  const [requireApproval, setRequireApproval] = useState(true)
  const [workflowResult, setWorkflowResult] = useState<any>(null)

  const { data: catalog } = useQuery({
    queryKey: ['agent-catalog'],
    queryFn: async () => (await api.get('/agents/catalog')).data,
  })

  const { data: profile } = useQuery({
    queryKey: ['dataset-profile', activeDatasetId],
    enabled: !!activeDatasetId,
    queryFn: async () => (await api.get(`/datasets/${activeDatasetId}/profile`)).data,
  })

  const { data: executions = [], refetch: refetchExecutions } = useQuery({
    queryKey: ['agent-executions', activeProjectId],
    enabled: !!activeProjectId,
    queryFn: async () => (await api.get(`/agents/executions/${activeProjectId}`)).data,
  })

  const { data: approvals = [], refetch: refetchApprovals } = useQuery({
    queryKey: ['approvals', activeProjectId],
    enabled: !!activeProjectId,
    queryFn: async () => (await api.get(`/agents/approvals/${activeProjectId}`)).data,
  })

  const runWorkflow = useMutation({
    mutationFn: async () =>
      (
        await api.post('/agents/run', {
          project_id: activeProjectId,
          dataset_id: activeDatasetId,
          objective,
          target_column: targetColumn || null,
          require_approval: requireApproval,
        })
      ).data,
    onSuccess: (res) => {
      setWorkflowResult(res)
      refetchApprovals()
      refetchExecutions()
      addToast('success', 'LangGraph multi-agent workflow completed.')
    },
    onError: (err) => addToast('error', getApiError(err)),
  })

  const decideMutation = useMutation({
    mutationFn: async ({ id, decision }: { id: string; decision: 'approved' | 'rejected' }) =>
      (await api.post(`/agents/approvals/${id}/decide`, { decision })).data,
    onSuccess: () => {
      refetchApprovals()
      addToast('info', 'Approval decision recorded.')
    },
  })

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold">AI Agent Control Center (LangGraph)</h1>

      <Card title="13 Specialized Autonomous Agents">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
          {catalog?.agents?.map((ag: any) => {
            const latest = executions.find((ex: any) => ex.agent_name.includes(ag.name.split(' ')[0]))
            return (
              <div key={ag.id} className="p-3 rounded-lg border border-slate-800 bg-slate-900/50">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 font-semibold text-sky-400">
                    <Bot size={14} /> {ag.id}. {ag.name}
                  </div>
                  <Badge label={latest ? latest.status : 'ready'} tone={latest?.status === 'failed' ? 'danger' : latest ? 'success' : 'info'} />
                </div>
                <p className="text-slate-400 mt-1">{ag.role}</p>
              </div>
            )
          })}
        </div>
      </Card>

      {activeProjectId && activeDatasetId ? (
        <Card title="Execute Autonomous Multi-Agent Workflow">
          <div className="space-y-3 text-xs">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <input
                type="text"
                value={objective}
                onChange={(e) => setObjective(e.target.value)}
                className="md:col-span-2 rounded-lg bg-slate-900 border border-slate-700 px-3 py-2"
                placeholder="Workflow objective"
              />
              <select
                value={targetColumn}
                onChange={(e) => setTargetColumn(e.target.value)}
                className="rounded-lg bg-slate-900 border border-slate-700 px-3 py-2"
              >
                <option value="">Auto-detect Target Column</option>
                {profile?.columns
                  ?.filter((c: any) => c.semantic_type !== 'identifier')
                  .map((c: any) => (
                    <option key={c.name} value={c.name}>{c.name} ({c.semantic_type})</option>
                  ))}
              </select>
            </div>
            <div className="flex items-center justify-between">
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={requireApproval} onChange={(e) => setRequireApproval(e.target.checked)} />
                <span>Require Human-in-the-Loop Approval Checkpoint</span>
              </label>
              <button
                onClick={() => runWorkflow.mutate()}
                disabled={runWorkflow.isPending}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-semibold disabled:opacity-50"
              >
                <Play size={14} /> {runWorkflow.isPending ? 'Running Agents...' : 'Run Agent Workflow'}
              </button>
            </div>
          </div>
        </Card>
      ) : (
        <EmptyState title="No active dataset" description="Select a project and dataset to run the multi-agent workflow." />
      )}

      {workflowResult && (
        <Card title="AI Analyst–Reviewer Debate & Business Insights">
          <p className="text-xs text-slate-300 mb-3">{workflowResult.business_insights?.executive_narrative}</p>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
            <div>
              <h4 className="font-semibold text-emerald-400 mb-2">Accepted Findings ({workflowResult.debate?.accepted_findings?.length || 0})</h4>
              {workflowResult.debate?.accepted_findings?.map((f: any, i: number) => (
                <div key={i} className="p-2 rounded bg-emerald-950/30 border border-emerald-500/30 mb-2">{f.claim}</div>
              ))}
            </div>
            <div>
              <h4 className="font-semibold text-rose-400 mb-2">Rejected Findings ({workflowResult.debate?.rejected_findings?.length || 0})</h4>
              {workflowResult.debate?.rejected_findings?.map((f: any, i: number) => (
                <div key={i} className="p-2 rounded bg-rose-950/30 border border-rose-500/30 mb-2">
                  <div>{f.claim}</div>
                  <div className="text-rose-300 mt-1">Reason: {f.reason}</div>
                </div>
              ))}
            </div>
          </div>
        </Card>
      )}

      {executions.length > 0 && (
        <Card title="Agent Execution History & Telemetry" subtitle="Persisted LangGraph stage runs, tool summaries, errors, and execution durations.">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2 px-3">Agent</th>
                  <th className="py-2 px-3">Stage</th>
                  <th className="py-2 px-3">Status</th>
                  <th className="py-2 px-3">Duration</th>
                  <th className="py-2 px-3">Execution Summary</th>
                  <th className="py-2 px-3">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {executions.map((ex: any) => (
                  <tr key={ex.id}>
                    <td className="py-2 px-3 font-semibold">{ex.agent_name}</td>
                    <td className="py-2 px-3"><Badge label={ex.stage} tone="info" /></td>
                    <td className="py-2 px-3"><Badge label={ex.status} tone={ex.status === 'failed' ? 'danger' : 'success'} /></td>
                    <td className="py-2 px-3 text-slate-400 whitespace-nowrap">
                      <span className="inline-flex items-center gap-1"><Clock size={12} /> {ex.duration_ms ?? 0} ms</span>
                    </td>
                    <td className="py-2 px-3 font-mono text-[11px] text-slate-300">
                      {ex.error_message ? <span className="text-rose-400">{ex.error_message}</span> : JSON.stringify(ex.output)}
                    </td>
                    <td className="py-2 px-3 text-slate-400 whitespace-nowrap">{new Date(ex.created_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {approvals.length > 0 && (
        <Card title="Pending & Historical Approval Requests">
          <div className="space-y-2 text-xs">
            {approvals.map((a: any) => (
              <div key={a.id} className="p-3 rounded-lg border border-slate-800 flex items-center justify-between">
                <div>
                  <div className="font-semibold">{a.title}</div>
                  <Badge label={a.status} tone={a.status === 'approved' ? 'success' : a.status === 'rejected' ? 'danger' : 'warning'} />
                </div>
                {a.status === 'pending' && (
                  <div className="flex gap-2">
                    <button
                      onClick={() => decideMutation.mutate({ id: a.id, decision: 'approved' })}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-emerald-600 text-white"
                    >
                      <Check size={12} /> Approve
                    </button>
                    <button
                      onClick={() => decideMutation.mutate({ id: a.id, decision: 'rejected' })}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-rose-600 text-white"
                    >
                      <X size={12} /> Reject
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  )
}
