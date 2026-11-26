import React, { useEffect } from 'react'
import { useAppStore } from '../store/useAppStore'
import UIIcon from './UIIcon.jsx'

const isMetric = (value) => typeof value === 'number' && Number.isFinite(value)
const seconds = (value) => isMetric(value) ? `${value.toFixed(3)} s` : '—'
const number = (value, unit, digits = 1) => (
  isMetric(value) ? `${value.toFixed(digits)} ${unit}` : '—'
)

export default function ToastNotification() {
  const { toastData, closeToast } = useAppStore()

  useEffect(() => {
    if (toastData) {
      // Auto-hide dopo 6 secondi
      const timer = setTimeout(() => {
        closeToast()
      }, 12000)
      return () => clearTimeout(timer)
    }
  }, [toastData, closeToast])

  if (!toastData) return null

  const { type, title, metrics } = toastData
  const cpuPercent = metrics?.rag_engine_cpu_percent ?? metrics?.cpu_percent

  return (
    <div className="toast-card">
        <div className="flex items-center justify-between mb-2">
          <div className="flex items-center gap-2">
            <span className={`toast-icon ${type === 'success' ? '' : 'is-error'}`}><UIIcon name={type === 'success' ? 'check' : 'warning'} size={14} /></span>
            <span className="text-xs font-semibold">{title}</span>
          </div>
          <button onClick={closeToast} className="quiet-icon-btn" aria-label="Chiudi notifica"><UIIcon name="close" size={12} /></button>
        </div>

        {metrics && (
          <div className="mt-3 space-y-2 border-t border-[#292a26] pt-3 font-mono text-[9px] text-muted">
            <div className="flex justify-between">
              <span className="flex items-center gap-1"><UIIcon name="document" size={10} />Ingestion OCR</span>
              <span className="text-text">{seconds(metrics.ingestion_sec)}</span>
            </div>
            <div className="flex justify-between">
              <span className="flex items-center gap-1"><UIIcon name="layers" size={10} />Indexing vector</span>
              <span className="text-text">{seconds(metrics.indexing_sec)}</span>
            </div>
            <div className="flex justify-between">
              <span className="flex items-center gap-1"><UIIcon name="cpu" size={10} />CPU motore</span>
              <span className={cpuPercent > 80 ? 'text-[#c8786e]' : 'text-[#8fab86]'}>{number(cpuPercent, '%')}</span>
            </div>
            <div className="flex justify-between">
              <span className="flex items-center gap-1"><UIIcon name="database" size={10} />RAM peak</span>
              <span className="text-text">{number(metrics.ram_peak_mb, 'MB')}</span>
            </div>
          </div>
        )}
        <div className="absolute bottom-0 left-0 h-[2px] bg-[#4b8cff] animate-shrinkWidth" style={{width: '100%'}} />
    </div>
  )
}
