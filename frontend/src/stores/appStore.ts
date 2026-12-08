import { create } from 'zustand'

export interface UserInfo {
  id: string
  email: string
  full_name: string
  role: string
}

export interface ToastItem {
  id: string
  type: 'success' | 'error' | 'info'
  message: string
}

interface AppState {
  token: string | null
  user: UserInfo | null
  activeProjectId: string | null
  activeDatasetId: string | null
  theme: 'dark' | 'light'
  toasts: ToastItem[]
  setAuth: (token: string, user: UserInfo) => void
  logout: () => void
  setActiveProjectId: (id: string | null) => void
  setActiveDatasetId: (id: string | null) => void
  toggleTheme: () => void
  addToast: (type: ToastItem['type'], message: string) => void
  removeToast: (id: string) => void
}

const savedToken = localStorage.getItem('genesis_token')
const savedUser = localStorage.getItem('genesis_user')
const savedProject = localStorage.getItem('genesis_project_id')
const savedDataset = localStorage.getItem('genesis_dataset_id')

export const useAppStore = create<AppState>((set) => ({
  token: savedToken,
  user: savedUser ? JSON.parse(savedUser) : null,
  activeProjectId: savedProject,
  activeDatasetId: savedDataset,
  theme: 'dark',
  toasts: [],
  setAuth: (token, user) => {
    localStorage.setItem('genesis_token', token)
    localStorage.setItem('genesis_user', JSON.stringify(user))
    set({ token, user })
  },
  logout: () => {
    localStorage.removeItem('genesis_token')
    localStorage.removeItem('genesis_user')
    localStorage.removeItem('genesis_project_id')
    localStorage.removeItem('genesis_dataset_id')
    set({ token: null, user: null, activeProjectId: null, activeDatasetId: null })
  },
  setActiveProjectId: (id) => {
    if (id) localStorage.setItem('genesis_project_id', id)
    else localStorage.removeItem('genesis_project_id')
    set({ activeProjectId: id, activeDatasetId: null })
  },
  setActiveDatasetId: (id) => {
    if (id) localStorage.setItem('genesis_dataset_id', id)
    else localStorage.removeItem('genesis_dataset_id')
    set({ activeDatasetId: id })
  },
  toggleTheme: () =>
    set((state) => {
      const next = state.theme === 'dark' ? 'light' : 'dark'
      document.documentElement.classList.toggle('dark', next === 'dark')
      return { theme: next }
    }),
  addToast: (type, message) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`
    set((s) => ({ toasts: [...s.toasts, { id, type, message }] }))
    setTimeout(() => {
      set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) }))
    }, 4500)
  },
  removeToast: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
}))
