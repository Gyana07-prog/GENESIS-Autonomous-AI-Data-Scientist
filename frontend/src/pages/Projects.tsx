import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, Check, Edit3, Plus, Search, Trash2, X } from 'lucide-react'
import { api, getApiError } from '../services/api'
import { useAppStore } from '../stores/appStore'
import { Badge, Card, EmptyState } from '../components/common/UI'

export const Projects: React.FC = () => {
  const navigate = useNavigate()
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [search, setSearch] = useState('')
  const [editingId, setEditingId] = useState<string | null>(null)
  const [editName, setEditName] = useState('')
  const [editDesc, setEditDesc] = useState('')
  const qc = useQueryClient()
  const { activeProjectId, setActiveProjectId, addToast } = useAppStore()

  const { data: projects = [] } = useQuery({
    queryKey: ['projects'],
    queryFn: async () => (await api.get('/projects')).data,
  })

  const createMutation = useMutation({
    mutationFn: async () => (await api.post('/projects', { name, description })).data,
    onSuccess: (proj) => {
      qc.invalidateQueries({ queryKey: ['projects'] })
      qc.invalidateQueries({ queryKey: ['dashboard-summary'] })
      setActiveProjectId(proj.id)
      setName('')
      setDescription('')
      addToast('success', `Project "${proj.name}" created.`)
    },
    onError: (err) => addToast('error', getApiError(err)),
  })

  const updateMutation = useMutation({
    mutationFn: async (id: string) =>
      (await api.patch(`/projects/${id}`, { name: editName, description: editDesc })).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['projects'] })
      setEditingId(null)
      addToast('success', 'Project updated.')
    },
    onError: (err) => addToast('error', getApiError(err)),
  })

  const deleteMutation = useMutation({
    mutationFn: async (id: string) => api.delete(`/projects/${id}`),
    onSuccess: (_, id) => {
      qc.invalidateQueries({ queryKey: ['projects'] })
      qc.invalidateQueries({ queryKey: ['dashboard-summary'] })
      if (activeProjectId === id) setActiveProjectId(null)
      addToast('info', 'Project deleted.')
    },
    onError: (err) => addToast('error', getApiError(err)),
  })

  const filtered = projects.filter((p: any) =>
    `${p.name} ${p.description || ''}`.toLowerCase().includes(search.toLowerCase())
  )

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-xl font-bold">Projects</h1>
        <div className="relative">
          <Search size={14} className="absolute left-3 top-2.5 text-slate-400" />
          <input
            type="text"
            placeholder="Filter projects..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-8 pr-3 py-1.5 rounded-lg bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 text-xs"
          />
        </div>
      </div>

      <Card title="Create New Data Science Project">
        <form
          onSubmit={(e) => {
            e.preventDefault()
            createMutation.mutate()
          }}
          className="grid grid-cols-1 md:grid-cols-3 gap-3"
        >
          <input
            type="text"
            required
            placeholder="Project Name (e.g. Customer Churn)"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="rounded-lg bg-slate-100 dark:bg-slate-900 border border-slate-300 dark:border-slate-700 px-3 py-2 text-xs"
          />
          <input
            type="text"
            placeholder="Description (optional)"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            className="rounded-lg bg-slate-100 dark:bg-slate-900 border border-slate-300 dark:border-slate-700 px-3 py-2 text-xs"
          />
          <button
            type="submit"
            disabled={createMutation.isPending}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white px-4 py-2 text-xs font-semibold"
          >
            <Plus size={15} /> Create Project
          </button>
        </form>
      </Card>

      {filtered.length === 0 ? (
        <EmptyState title="No matching projects" description="Create a new project above to upload datasets and train models." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {filtered.map((p: any) => {
            const isActive = p.id === activeProjectId
            const isEditing = editingId === p.id
            return (
              <Card
                key={p.id}
                title={isEditing ? undefined : p.name}
                subtitle={isEditing ? undefined : p.description || 'No description'}
                action={!isEditing && isActive ? <Badge label="Active" tone="success" /> : undefined}
              >
                {isEditing ? (
                  <div className="space-y-2 text-xs">
                    <input
                      value={editName}
                      onChange={(e) => setEditName(e.target.value)}
                      className="w-full rounded bg-slate-900 border border-slate-700 px-2.5 py-1.5"
                    />
                    <input
                      value={editDesc}
                      onChange={(e) => setEditDesc(e.target.value)}
                      placeholder="Description"
                      className="w-full rounded bg-slate-900 border border-slate-700 px-2.5 py-1.5"
                    />
                    <div className="flex gap-2">
                      <button
                        onClick={() => updateMutation.mutate(p.id)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-emerald-600 text-white"
                      >
                        <Check size={12} /> Save
                      </button>
                      <button
                        onClick={() => setEditingId(null)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-slate-700 text-white"
                      >
                        <X size={12} /> Cancel
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="flex items-center justify-between pt-2 border-t border-slate-200 dark:border-slate-800">
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => setActiveProjectId(p.id)}
                        className={`inline-flex items-center gap-1 text-xs font-medium px-2.5 py-1.5 rounded-md ${
                          isActive
                            ? 'bg-emerald-500/15 text-emerald-400'
                            : 'bg-slate-100 dark:bg-slate-800 hover:bg-sky-500/20 text-sky-400'
                        }`}
                      >
                        <Check size={13} /> {isActive ? 'Selected' : 'Select'}
                      </button>
                      <button
                        onClick={() => {
                          setActiveProjectId(p.id)
                          navigate('/datasets')
                        }}
                        className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-sky-400"
                      >
                        Datasets <ArrowRight size={12} />
                      </button>
                    </div>
                    <div className="flex items-center gap-1">
                      <button
                        onClick={() => {
                          setEditingId(p.id)
                          setEditName(p.name)
                          setEditDesc(p.description || '')
                        }}
                        className="p-1.5 rounded-md text-slate-400 hover:text-sky-400"
                        title="Edit project"
                      >
                        <Edit3 size={14} />
                      </button>
                      <button
                        onClick={() => {
                          if (window.confirm(`Delete project "${p.name}" and all its datasets/models?`)) {
                            deleteMutation.mutate(p.id)
                          }
                        }}
                        className="p-1.5 rounded-md text-slate-400 hover:text-rose-400 hover:bg-rose-500/10"
                        title="Delete project"
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </div>
                )}
              </Card>
            )
          })}
        </div>
      )}
    </div>
  )
}
