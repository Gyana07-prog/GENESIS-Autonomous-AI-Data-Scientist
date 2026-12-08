import React from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { useAppStore } from './stores/appStore'
import { AppLayout } from './components/layout/AppLayout'
import { Login } from './pages/Login'
import { Dashboard } from './pages/Dashboard'
import { Projects } from './pages/Projects'
import { DatasetExplorer } from './pages/DatasetExplorer'
import { DataCleaning } from './pages/DataCleaning'
import { EDAStudio } from './pages/EDAStudio'
import { FeatureEngineering } from './pages/FeatureEngineering'
import { MLLaboratory } from './pages/MLLaboratory'
import { AutoMLExperiments } from './pages/AutoMLExperiments'
import { AgentCenter } from './pages/AgentCenter'
import { ExplainableAI } from './pages/ExplainableAI'
import { GenesisChat } from './pages/GenesisChat'
import { Simulation } from './pages/Simulation'
import { ModelRegistry } from './pages/ModelRegistry'
import { Monitoring } from './pages/Monitoring'
import { Reports } from './pages/Reports'
import { Settings } from './pages/Settings'

const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const token = useAppStore((s) => s.token)
  if (!token) return <Navigate to="/login" replace />
  return <>{children}</>
}

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route
          path="/"
          element={
            <ProtectedRoute>
              <AppLayout />
            </ProtectedRoute>
          }
        >
          <Route index element={<Dashboard />} />
          <Route path="projects" element={<Projects />} />
          <Route path="datasets" element={<DatasetExplorer />} />
          <Route path="cleaning" element={<DataCleaning />} />
          <Route path="eda" element={<EDAStudio />} />
          <Route path="features" element={<FeatureEngineering />} />
          <Route path="ml-lab" element={<MLLaboratory />} />
          <Route path="automl" element={<AutoMLExperiments />} />
          <Route path="agents" element={<AgentCenter />} />
          <Route path="explainable-ai" element={<ExplainableAI />} />
          <Route path="chat" element={<GenesisChat />} />
          <Route path="simulation" element={<Simulation />} />
          <Route path="models" element={<ModelRegistry />} />
          <Route path="monitoring" element={<Monitoring />} />
          <Route path="reports" element={<Reports />} />
          <Route path="settings" element={<Settings />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}

export default App
