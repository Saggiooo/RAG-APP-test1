import React, { useMemo } from 'react'
import { useAppStore } from '../../store/useAppStore'

export default function MetricsPanel() {
  const { closeMetrics, ragProvider, metricsMode, selectedMetrics, messages } = useAppStore()

  // Calcolo Logica Dati (Memoizzato per performance)
  const displayData = useMemo(() => {
    // 1. MODALITÀ SINGOLA: Usa i dati del messaggio cliccato
    if (metricsMode === 'single') {
      return selectedMetrics
    }

    // 2. MODALITÀ GLOBALE: Calcola la media di tutti i messaggi ASSISTANT con metriche
    if (metricsMode === 'global') {
      const validMsgs = messages.filter(m => m.role === 'assistant' && m.metrics)
      const count = validMsgs.length

      if (count === 0) return null

      // Somma tutto
      const totals = validMsgs.reduce((acc, curr) => {
        const m = curr.metrics
        return {
          total_latency_sec: acc.total_latency_sec + (m.total_latency_sec || 0),
          retrieval_latency_sec: acc.retrieval_latency_sec + (m.retrieval_latency_sec || 0),
          generation_latency_sec: acc.generation_latency_sec + (m.generation_latency_sec || 0),
          ram_usage_mb: acc.ram_usage_mb + (m.ram_usage_mb || 0),
          cpu_percent: acc.cpu_percent + (m.cpu_percent || 0)
        }
      }, { total_latency_sec: 0, retrieval_latency_sec: 0, generation_latency_sec: 0, ram_usage_mb: 0, cpu_percent: 0 })

      // Calcola medie
      return {
        total_latency_sec: totals.total_latency_sec / count,
        retrieval_latency_sec: totals.retrieval_latency_sec / count,
        generation_latency_sec: totals.generation_latency_sec / count,
        ram_usage_mb: totals.ram_usage_mb / count,
        cpu_percent: totals.cpu_percent / count,
        query_count: count // Campo extra per dire su quanti messaggi è basata la media
      }
    }
    return null
  }, [metricsMode, selectedMetrics, messages])

  if (!displayData) {
    return (
      <div className="flex flex-col h-full animate-fadeIn">
        <div className="flex justify-between items-center mb-6">
          <h2 className="text-xl font-bold">Metriche</h2>
          <button onClick={closeMetrics} className="hover:bg-white/10 rounded p-1">❌</button>
        </div>
        <div className="text-center text-muted mt-10">
          <div className="text-4xl mb-2">📉</div>
          <p>Nessun dato disponibile.</p>
          <p className="text-xs mt-2">Inizia una conversazione o clicca su una risposta specifica.</p>
        </div>
      </div>
    )
  }

  // Estrazione dati per rendering
  const { 
    total_latency_sec, 
    retrieval_latency_sec, 
    generation_latency_sec,
    ram_usage_mb,
    cpu_percent,
    query_count // Esiste solo in global mode
  } = displayData

  const retrievalPct = (retrieval_latency_sec / total_latency_sec) * 100
  const genPct = (generation_latency_sec / total_latency_sec) * 100

  return (
    <div className="flex flex-col h-full animate-fadeIn">
      {/* Header */}
      <div className="flex justify-between items-center mb-6 border-b border-gray-700 pb-4">
        <div>
          <h2 className="text-xl font-bold flex items-center gap-2">
            {metricsMode === 'global' ? '📊 Media Sessione' : '⚡ Dettaglio Query'}
          </h2>
          <div className="text-xs text-blue-400 font-mono mt-1">
            {ragProvider || 'RAG'} • {metricsMode === 'global' ? `${query_count} messaggi` : 'Singolo Evento'}
          </div>
        </div>
        <button 
          onClick={closeMetrics} 
          className="text-gray-400 hover:text-white transition-colors p-2 rounded-full hover:bg-white/10"
        >
          ✕
        </button>
      </div>

      {/* Body */}
      <div className="space-y-6 overflow-y-auto pr-2 custom-scrollbar">
        
        {/* Main KPI */}
        <div className="bg-soft p-4 rounded-xl border border-gray-700 shadow-sm">
          <div className="text-sm text-muted mb-1">
            {metricsMode === 'global' ? 'Tempo Medio Risposta' : 'Tempo Risposta'}
          </div>
          <div className="text-4xl font-mono font-bold text-green-400">
            {total_latency_sec.toFixed(2)}s
          </div>
        </div>

        {/* Breakdown */}
        <div>
          <h3 className="text-sm font-semibold mb-3 text-gray-300">Pipeline Breakdown</h3>
          
          <div className="mb-4">
            <div className="flex justify-between text-xs mb-1">
              <span>🔎 Retrieval</span>
              <span className="font-mono">{retrieval_latency_sec.toFixed(3)}s</span>
            </div>
            <div className="h-2 w-full bg-gray-700 rounded-full overflow-hidden">
              <div className="h-full bg-blue-500 transition-all duration-500" style={{ width: `${Math.max(retrievalPct, 5)}%` }}></div>
            </div>
          </div>

          <div>
            <div className="flex justify-between text-xs mb-1">
              <span>🤖 LLM Generation</span>
              <span className="font-mono">{generation_latency_sec.toFixed(3)}s</span>
            </div>
            <div className="h-2 w-full bg-gray-700 rounded-full overflow-hidden">
              <div className="h-full bg-purple-500 transition-all duration-500" style={{ width: `${Math.max(genPct, 5)}%` }}></div>
            </div>
          </div>
        </div>

        <div className="border-t border-gray-700 my-2"></div>

        {/* Hardware Stats */}
        <h3 className="text-sm font-semibold mb-3 text-gray-300">Risorse Server (Snapshot)</h3>
        <div className="grid grid-cols-2 gap-3">
          <div className="bg-soft p-3 rounded-lg border border-gray-700">
            <div className="text-xs text-muted mb-1">🧠 RAM</div>
            <div className="text-lg font-mono font-bold text-yellow-400">
              {ram_usage_mb.toFixed(0)} MB
            </div>
          </div>
          <div className="bg-soft p-3 rounded-lg border border-gray-700">
            <div className="text-xs text-muted mb-1">⚡ CPU</div>
            <div className="text-lg font-mono font-bold text-red-400">
              {cpu_percent.toFixed(1)}%
            </div>
          </div>
        </div>

        {/* Info Box */}
        {metricsMode === 'global' && (
          <div className="bg-blue-900/20 p-3 rounded-lg border border-blue-800/50 mt-4 text-xs text-blue-300">
            <strong>Info:</strong> Stai visualizzando la media matematica di tutte le query in questa chat. Clicca sulle singole risposte per i dettagli puntuali.
          </div>
        )}
      </div>
    </div>
  )
}