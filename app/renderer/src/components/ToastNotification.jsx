import React, { useEffect } from 'react'
import { useAppStore } from '../store/useAppStore'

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

  return (
    <div className="fixed bottom-6 left-6 z-50 animate-slideUp">
      <div className="bg-gray-900 border border-gray-700 text-white rounded-lg shadow-2xl p-4 min-w-[280px] backdrop-blur-md bg-opacity-95">
        
        {/* Header Toast */}
        <div className="flex items-center justify-between mb-2">
          <div className="flex items-center gap-2">
            <span className="text-xl">{type === 'success' ? '✅' : 'ℹ️'}</span>
            <span className="font-bold text-sm">{title}</span>
          </div>
          <button onClick={closeToast} className="text-gray-400 hover:text-white text-xs">✕</button>
        </div>

        {/* Metriche Dettagliate */}
        {metrics && (
          <div className="text-xs space-y-1 text-gray-300 font-mono mt-2">
            <div className="flex justify-between">
              <span>📄 Ingestion (OCR):</span>
              <span className="text-yellow-400">{metrics.ingestion_sec}s</span>
            </div>
            <div className="flex justify-between">
              <span>🧠 Indexing (Vect):</span>
              <span className="text-blue-400">{metrics.indexing_sec}s</span>
            </div>
            <div className="border-t border-gray-700 my-1"></div>
            <div className="flex justify-between">
              <span>⚡ CPU Load:</span>
              <span className={metrics.cpu_percent > 80 ? 'text-red-400' : 'text-green-400'}>
                {metrics.cpu_percent}%
              </span>
            </div>
            <div className="flex justify-between">
              <span>💾 RAM Peak:</span>
              <span>{metrics.ram_peak_mb} MB</span>
            </div>
          </div>
        )}
        
        {/* Barra di progresso temporale (solo estetica) */}
        <div className="absolute bottom-0 left-0 h-1 bg-blue-600 rounded-bl-lg animate-shrinkWidth" style={{width: '100%'}}></div>
      </div>
    </div>
  )
}