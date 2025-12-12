import React from 'react'
import { useAppStore } from '../../store/useAppStore'

export default function MetricsPanel() {
  const { closeMetrics, lastBenchmark, ragProvider } = useAppStore()

  if (!lastBenchmark) {
    return (
      <div className="flex flex-col h-full">
        <div className="flex justify-between items-center mb-6">
          <h2 className="text-xl font-bold">Metriche Sistema</h2>
          <button onClick={closeMetrics} className="hover:bg-gray-200 dark:hover:bg-gray-700 rounded p-1">
            ❌
          </button>
        </div>
        <div className="text-center text-muted mt-10">
          <div className="text-4xl mb-2">📊</div>
          <p>Nessun dato disponibile.</p>
          <p className="text-sm">Esegui una query con <strong>Agent RAG</strong> per vedere le statistiche.</p>
        </div>
      </div>
    )
  }

  // Estrazione dati sicura
  const { 
    total_latency_sec = 0, 
    retrieval_latency_sec = 0, 
    generation_latency_sec = 0,
    ram_usage_mb = 0,
    cpu_percent = 0
  } = lastBenchmark

  // Calcolo percentuali per barre grafiche
  const retrievalPct = (retrieval_latency_sec / total_latency_sec) * 100
  const genPct = (generation_latency_sec / total_latency_sec) * 100

  return (
    <div className="flex flex-col h-full animate-fadeIn">
      {/* Header */}
      <div className="flex justify-between items-center mb-6 border-b border-gray-700 pb-2">
        <div>
          <h2 className="text-xl font-bold">Metriche Live</h2>
          <span className="text-xs text-blue-400 font-mono">{ragProvider || 'RAG'}</span>
        </div>
        <button 
          onClick={closeMetrics} 
          className="text-gray-400 hover:text-white transition-colors p-2 rounded-full hover:bg-white/10"
          title="Chiudi"
        >
          ✕
        </button>
      </div>

      {/* Main Stats Grid */}
      <div className="space-y-6 overflow-y-auto pr-2 custom-scrollbar">
        
        {/* Latenza Totale */}
        <div className="bg-soft p-4 rounded-xl border border-gray-700">
          <div className="text-sm text-muted mb-1">Tempo Totale Risposta</div>
          <div className="text-3xl font-mono font-bold text-green-400">
            {total_latency_sec.toFixed(2)}s
          </div>
        </div>

        {/* Breakdown Latenza */}
        <div>
          <h3 className="text-sm font-semibold mb-3 text-gray-300">Decomposizione Tempi</h3>
          
          {/* Retrieval Bar */}
          <div className="mb-4">
            <div className="flex justify-between text-xs mb-1">
              <span>🔎 Retrieval (Vettoriale)</span>
              <span className="font-mono">{retrieval_latency_sec.toFixed(3)}s</span>
            </div>
            <div className="h-2 w-full bg-gray-700 rounded-full overflow-hidden">
              <div 
                className="h-full bg-blue-500" 
                style={{ width: `${Math.max(retrievalPct, 5)}%` }}
              ></div>
            </div>
          </div>

          {/* Generation Bar */}
          <div>
            <div className="flex justify-between text-xs mb-1">
              <span>🤖 Generazione (LLM)</span>
              <span className="font-mono">{generation_latency_sec.toFixed(3)}s</span>
            </div>
            <div className="h-2 w-full bg-gray-700 rounded-full overflow-hidden">
              <div 
                className="h-full bg-purple-500" 
                style={{ width: `${Math.max(genPct, 5)}%` }}
              ></div>
            </div>
          </div>
        </div>

        <div className="border-t border-gray-700 my-4"></div>

        {/* Hardware Stats */}
        <h3 className="text-sm font-semibold mb-3 text-gray-300">Consumo Risorse (Server)</h3>
        <div className="grid grid-cols-2 gap-3">
          
          <div className="bg-soft p-3 rounded-lg border border-gray-700">
            <div className="text-xs text-muted mb-1">🧠 RAM Usata</div>
            <div className="text-lg font-mono font-bold text-yellow-400">
              {ram_usage_mb.toFixed(0)} MB
            </div>
          </div>

          <div className="bg-soft p-3 rounded-lg border border-gray-700">
            <div className="text-xs text-muted mb-1">⚡ CPU Load</div>
            <div className="text-lg font-mono font-bold text-red-400">
              {cpu_percent}%
            </div>
          </div>

        </div>

        {/* Info Aggiuntive */}
        <div className="bg-blue-900/20 p-3 rounded-lg border border-blue-800/50 mt-4">
          <div className="text-xs text-blue-300">
            <strong>Nota:</strong> Questi dati provengono dal backend Python in tempo reale durante l'ultima esecuzione.
          </div>
        </div>

      </div>
    </div>
  )
}