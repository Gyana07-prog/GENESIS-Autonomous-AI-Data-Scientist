import React from 'react'

export const Card: React.FC<{
  title?: string
  subtitle?: string
  children: React.ReactNode
  className?: string
  action?: React.ReactNode
}> = ({ title, subtitle, children, className = '', action }) => (
  <div
    className={`rounded-xl border border-slate-200/80 dark:border-slate-800/90 bg-white dark:bg-genesis-card/95 p-5 shadow-sm transition-colors ${className}`}
  >
    {(title || action) && (
      <div className="flex flex-wrap items-start justify-between gap-4 mb-4">
        <div>
          {title && <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">{title}</h3>}
          {subtitle && <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">{subtitle}</p>}
        </div>
        {action}
      </div>
    )}
    {children}
  </div>
)

export const StatCard: React.FC<{
  label: string
  value: string | number
  hint?: string
  icon: React.ReactNode
  accent?: string
}> = ({ label, value, hint, icon, accent = 'from-sky-500/20 to-cyan-500/10 text-sky-400' }) => (
  <div className="rounded-xl border border-slate-200/80 dark:border-slate-800 bg-white dark:bg-genesis-card p-4 shadow-sm">
    <div className="flex items-center justify-between gap-3">
      <div>
        <div className="text-[11px] uppercase tracking-wider font-medium text-slate-500 dark:text-slate-400">{label}</div>
        <div className="text-2xl font-bold mt-1 text-slate-900 dark:text-white">{value}</div>
        {hint && <div className="text-[11px] text-slate-400 mt-0.5">{hint}</div>}
      </div>
      <div className={`h-10 w-10 rounded-xl bg-gradient-to-br ${accent} flex items-center justify-center shrink-0`}>
        {icon}
      </div>
    </div>
  </div>
)

export const EmptyState: React.FC<{ title: string; description: string; action?: React.ReactNode }> = ({
  title,
  description,
  action,
}) => (
  <div className="rounded-xl border border-dashed border-slate-300 dark:border-slate-700/80 bg-slate-50/40 dark:bg-slate-900/30 p-10 text-center">
    <h3 className="text-sm font-semibold text-slate-700 dark:text-slate-200">{title}</h3>
    <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 max-w-md mx-auto">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
)

export const LoadingSkeleton: React.FC<{ lines?: number }> = ({ lines = 4 }) => (
  <div className="space-y-3 animate-pulse">
    {Array.from({ length: lines }).map((_, idx) => (
      <div key={idx} className="h-4 bg-slate-200 dark:bg-slate-800 rounded w-full" />
    ))}
  </div>
)

export const Badge: React.FC<{ label: string; tone?: 'info' | 'success' | 'warning' | 'danger' }> = ({
  label,
  tone = 'info',
}) => {
  const colors = {
    info: 'bg-sky-500/15 text-sky-400 border-sky-500/30',
    success: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
    warning: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
    danger: 'bg-rose-500/15 text-rose-400 border-rose-500/30',
  }
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium border ${colors[tone]}`}>
      {label}
    </span>
  )
}
