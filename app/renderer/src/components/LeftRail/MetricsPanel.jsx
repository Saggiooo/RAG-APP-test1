import React, { useMemo } from 'react'
import { useAppStore } from '../../store/useAppStore'

export default function MetricsPanel() {
  const { closeMetrics, ragProvider, metricsMode, selectedMetrics, messages } = useAppStore()

  // Calcolo Logica Dati
  const displayData = useMemo(() => {
    if (metricsMode === 'single') return selectedMetrics

    if (metricsMode === 'global') {
      const validMsgs = messages.filter(m => m.role === 'assistant' && m.metrics)
      const count = validMsgs.length
      if (count === 0) return null

      const totals = validMsgs.reduce((acc, curr) => {
        const m = curr.metrics
        return {
          total_latency_sec: acc.total_latency_sec + (m.total_latency_sec || 0),
          routing_latency_sec: acc.routing_latency_sec + (m.routing_latency_sec || 0),
          retrieval_latency_sec: acc.retrieval_latency_sec + (m.retrieval_latency_sec || 0),
          generation_latency_sec: acc.generation_latency_sec + (m.generation_latency_sec || 0),
          ram_usage_mb: acc.ram_usage_mb + (m.ram_usage_mb || 0),
          cpu_percent: acc.cpu_percent + (m.cpu_percent || 0),
          // 👇 Accumulo Token
          input_tokens: acc.input_tokens + (m.input_tokens || 0),
          output_tokens: acc.output_tokens + (m.output_tokens || 0)
        }
      }, { total_latency_sec: 0, routing_latency_sec: 0, retrieval_latency_sec: 0, generation_latency_sec: 0, ram_usage_mb: 0, cpu_percent: 0, input_tokens: 0, output_tokens: 0 })

      return {
        total_latency_sec: totals.total_latency_sec / count,
        routing_latency_sec: totals.routing_latency_sec / count,
        retrieval_latency_sec: totals.retrieval_latency_sec / count,
        generation_latency_sec: totals.generation_latency_sec / count,
        ram_usage_mb: totals.ram_usage_mb / count,
        cpu_percent: totals.cpu_percent / count,
        // 👇 Media Token
        input_tokens: Math.round(totals.input_tokens / count),
        output_tokens: Math.round(totals.output_tokens / count),
        query_count: count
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
        </div>
      </div>
    )
  }

  const { 
    total_latency_sec, 
    routing_latency_sec = 0,
    retrieval_latency_sec, 
    generation_latency_sec,
    ram_usage_mb,
    cpu_percent,
    input_tokens = 0,
    output_tokens = 0,
    query_count 
  } = displayData

  // Calcolo percentuali
  const routePct = (routing_latency_sec / total_latency_sec) * 100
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
        <button onClick={closeMetrics} className="text-gray-400 hover:text-white transition-colors p-2 rounded-full hover:bg-white/10">✕</button>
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

        {/* 🔢 TOKENS ECONOMY (NUOVA SEZIONE) */}
        <div>
          <h3 className="text-sm font-semibold mb-3 text-gray-300">Token Economy {metricsMode === 'global' && '(Media)'}</h3>
          <div className="grid grid-cols-2 gap-3">
            <div className="bg-gray-800/50 p-3 rounded-lg border border-gray-600">
              <div className="text-xs text-gray-400 mb-1">📥 Input (Context)</div>
              <div className="text-xl font-mono font-bold text-white">
                {input_tokens} <span className="text-xs font-normal text-muted">tok</span>
              </div>
            </div>
            <div className="bg-gray-800/50 p-3 rounded-lg border border-gray-600">
              <div className="text-xs text-gray-400 mb-1">📤 Output (Gen)</div>
              <div className="text-xl font-mono font-bold text-blue-300">
                {output_tokens} <span className="text-xs font-normal text-muted">tok</span>
              </div>
            </div>
          </div>
        </div>

        <div className="border-t border-gray-700 my-2"></div>

        {/* Breakdown Tempi */}
        <div>
          <h3 className="text-sm font-semibold mb-3 text-gray-300">Pipeline Breakdown</h3>
          
          <div className="mb-4">
            <div className="flex justify-between text-xs mb-1">
              <span className="flex items-center gap-1">🧠 Reasoning</span>
              <span className="font-mono text-orange-400">{routing_latency_sec.toFixed(2)}s</span>
            </div>
            <div className="h-2 w-full bg-gray-700 rounded-full overflow-hidden">
              <div className="h-full bg-orange-500 transition-all duration-500" style={{ width: `${Math.max(routePct, 5)}%` }}></div>
            </div>
          </div>

          <div className="mb-4">
            <div className="flex justify-between text-xs mb-1">
              <span>🔎 Retrieval</span>
              <span className="font-mono text-blue-400">{retrieval_latency_sec.toFixed(3)}s</span>
            </div>
            <div className="h-2 w-full bg-gray-700 rounded-full overflow-hidden">
              <div className="h-full bg-blue-500 transition-all duration-500" style={{ width: `${Math.max(retrievalPct, 5)}%` }}></div>
            </div>
          </div>

          <div>
            <div className="flex justify-between text-xs mb-1">
              <span>🤖 Generation</span>
              <span className="font-mono text-purple-400">{generation_latency_sec.toFixed(2)}s</span>
            </div>
            <div className="h-2 w-full bg-gray-700 rounded-full overflow-hidden">
              <div className="h-full bg-purple-500 transition-all duration-500" style={{ width: `${Math.max(genPct, 5)}%` }}></div>
            </div>
          </div>
        </div>

        <div className="border-t border-gray-700 my-2"></div>

        {/* Hardware Stats */}
        <h3 className="text-sm font-semibold mb-3 text-gray-300">Risorse Server</h3>
        <div className="grid grid-cols-2 gap-3">
          <div className="bg-soft p-3 rounded-lg border border-gray-700">
            <div className="text-xs text-muted mb-1">🧠 RAM</div>
            <div className="text-lg font-mono font-bold text-yellow-400">{ram_usage_mb.toFixed(0)} MB</div>
          </div>
          <div className="bg-soft p-3 rounded-lg border border-gray-700">
            <div className="text-xs text-muted mb-1">⚡ CPU</div>
            <div className="text-lg font-mono font-bold text-red-400">{cpu_percent.toFixed(1)}%</div>
          </div>
        </div>
      </div>
    </div>
  )
}