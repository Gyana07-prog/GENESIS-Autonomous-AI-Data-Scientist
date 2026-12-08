import React from 'react'
import { useQuery } from '@tanstack/react-query'
import axios from 'axios'
import { useAppStore } from '../stores/appStore'
import { Badge, Card } from '../components/common/UI'

export const Settings: React.FC = () => {
  const { user, theme, toggleTheme } = useAppStore()
  const { data: health } = useQuery({
    queryKey: ['system-health'],
    queryFn: async () => (await axios.get('/health')).data,
  })

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold">Platform Settings & Security</h1>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Card title="Workspace Account">
          <div className="space-y-2 text-xs">
            <div><span className="text-slate-400">Name:</span> {user?.full_name}</div>
            <div><span className="text-slate-400">Email:</span> {user?.email}</div>
            <div><span className="text-slate-400">Role:</span> <Badge label={user?.role || 'user'} tone="info" /></div>
          </div>
        </Card>

        <Card title="Appearance & Theme">
          <div className="flex items-center justify-between text-xs">
            <span>Current Theme: <strong>{theme}</strong></span>
            <button onClick={toggleTheme} className="px-3 py-1.5 rounded-lg bg-sky-600 text-white font-semibold">
              Switch to {theme === 'dark' ? 'Light' : 'Dark'} Mode
            </button>
          </div>
        </Card>

        <Card title="AI & Execution Engine">
          <div className="space-y-2 text-xs">
            <div><span className="text-slate-400">Environment:</span> {health?.env || 'development'}</div>
            <div><span className="text-slate-400">LLM Provider:</span> <Badge label={health?.llm_provider || 'none'} tone="info" /></div>
            <p className="text-slate-400 pt-1">
              GENESIS runs deterministic analytics, ML, AutoML, SHAP, and verification locally without requiring paid APIs.
            </p>
          </div>
        </Card>

        <Card title="Security Controls">
          <ul className="text-xs text-slate-300 space-y-1.5 list-disc pl-4">
            <li>Argon2id password hashing & expiring JWT authentication</li>
            <li>Strict project ownership & resource isolation</li>
            <li>Path traversal protection & sanitized filenames</li>
            <li>Read-only SQL ingestion (SELECT-only validation)</li>
            <li>SHA-256 artifact integrity verification before model loading</li>
          </ul>
        </Card>
      </div>
    </div>
  )
}
