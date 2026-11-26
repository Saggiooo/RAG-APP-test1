import React, { useMemo } from 'react'
import { useAppStore } from '../../store/useAppStore'
import UIIcon from '../UIIcon.jsx'

function MetricBar({ icon, label, value, percent, variant = 'blue' }) {
  return (
    <div className="metric-bar-row">
      <div className="metric-bar-meta">
        <span><UIIcon name={icon} size={11} />{label}</span>
        <span className={`font-mono metric-time is-${variant}`}>{value.toFixed(3)}s</span>
      </div>
      <div className="metric-bar-track">
        <div className={`metric-bar-fill is-${variant}`} style={{ width: `${Math.max(Math.min(percent, 100), 5)}%` }} />
      </div>
    </div>
  )
}

export default function MetricsPanel() {
  const { closeMetrics, ragPipeline, metricsMode, selectedMetrics, messages } = useAppStore()

  const displayData = useMemo(() => {
    if (metricsMode === 'single') return selectedMetrics
    if (metricsMode !== 'global') return null

    const validMessages = messages.filter((message) => message.role === 'assistant' && message.metrics)
    if (!validMessages.length) return null

    const fields = [
      'total_latency_sec', 'routing_latency_sec', 'retrieval_latency_sec',
      'reranking_latency_sec', 'visual_latency_sec', 'generation_latency_sec',
      'time_to_first_token_sec', 'ram_usage_mb', 'rag_engine_cpu_percent',
      'input_tokens', 'output_tokens',
    ]
    const totals = validMessages.reduce((result, message) => {
      fields.forEach((field) => { result[field] = (result[field] || 0) + (message.metrics[field] || 0) })
      return result
    }, {})
    const averaged = Object.fromEntries(fields.map((field) => [field, totals[field] / validMessages.length]))
    return {
      ...averaged,
      input_tokens: Math.round(averaged.input_tokens),
      output_tokens: Math.round(averaged.output_tokens),
      query_count: validMessages.length,
    }
  }, [metricsMode, selectedMetrics, messages])

  const header = (
    <div className="metrics-header">
      <div>
        <h2 className="metrics-heading">{metricsMode === 'global' ? 'Sessione' : 'Dettaglio query'}</h2>
        <div className="metrics-subheading">
          {ragPipeline || 'RAG'} · {metricsMode === 'global' ? (displayData?.query_count ? `${displayData.query_count} risposte` : 'media sessione') : 'singolo evento'}
        </div>
      </div>
      <button onClick={closeMetrics} className="quiet-icon-btn" title="Chiudi metriche" aria-label="Chiudi metriche"><UIIcon name="close" size={14} /></button>
    </div>
  )

  if (!displayData) {
    return (
      <div className="metrics-panel">
        {header}
        <div className="metric-empty">
          <UIIcon name="chart" size={28} />
          <div>
            <div className="text-sm text-text">Nessun dato disponibile</div>
            <div className="mt-1 text-[10px]">Le metriche appariranno dopo la prima risposta.</div>
          </div>
        </div>
      </div>
    )
  }

  const {
    total_latency_sec = 0, routing_latency_sec = 0, retrieval_latency_sec = 0,
    reranking_latency_sec = 0, visual_latency_sec = 0, generation_latency_sec = 0,
    time_to_first_token_sec = 0, ram_usage_mb = 0, rag_engine_cpu_percent = 0,
    input_tokens = 0, output_tokens = 0,
  } = displayData
  const safeTotal = Math.max(total_latency_sec, .000001)

  return (
    <div className="metrics-panel">
      {header}
      <div className="metrics-scroll custom-scrollbar">
        <div className="metric-hero">
          <div className="metric-label"><UIIcon name="clock" size={12} />{metricsMode === 'global' ? 'Tempo medio risposta' : 'Tempo risposta'}</div>
          <div className="metric-value">{total_latency_sec.toFixed(2)}s</div>
          {time_to_first_token_sec > 0 && <div className="mt-1 font-mono text-[8px] text-muted">TTFT {time_to_first_token_sec.toFixed(3)}s</div>}
        </div>

        <section className="metric-section">
          <h3 className="metric-section-title">Token economy {metricsMode === 'global' && '· media'}</h3>
          <div className="metric-grid">
            <div className="metric-card">
              <div className="metric-label"><UIIcon name="arrowUp" size={11} className="rotate-180" />Contesto</div>
              <div className="metric-card-value">{input_tokens} <span className="text-[8px] text-muted">tok</span></div>
            </div>
            <div className="metric-card is-output">
              <div className="metric-label"><UIIcon name="arrowUp" size={11} />Output</div>
              <div className="metric-card-value">{output_tokens} <span className="text-[8px] text-muted">tok</span></div>
            </div>
          </div>
        </section>

        <section className="metric-section">
          <h3 className="metric-section-title">Pipeline breakdown</h3>
          <MetricBar icon="spark" label="Reasoning" value={routing_latency_sec} percent={(routing_latency_sec / safeTotal) * 100} variant="orange" />
          {reranking_latency_sec > 0 && <MetricBar icon="rerank" label="Reranking" value={reranking_latency_sec} percent={(reranking_latency_sec / safeTotal) * 100} variant="cyan" />}
          {visual_latency_sec > 0 && <MetricBar icon="image" label="Visual escalation" value={visual_latency_sec} percent={(visual_latency_sec / safeTotal) * 100} variant="pink" />}
          <MetricBar icon="search" label="Retrieval" value={retrieval_latency_sec} percent={(retrieval_latency_sec / safeTotal) * 100} variant="blue" />
          <MetricBar icon="model" label="Generation" value={generation_latency_sec} percent={(generation_latency_sec / safeTotal) * 100} variant="purple" />
        </section>

        <section className="metric-section">
          <h3 className="metric-section-title">Risorse server</h3>
          <div className="metric-grid">
            <div className="metric-card is-memory">
              <div className="metric-label"><UIIcon name="database" size={11} />RAM snapshot</div>
              <div className="metric-card-value">{ram_usage_mb.toFixed(0)} <span className="text-[8px] text-muted">MB</span></div>
            </div>
            <div className="metric-card is-cpu">
              <div className="metric-label"><UIIcon name="cpu" size={11} />CPU motore</div>
              <div className="metric-card-value">{rag_engine_cpu_percent.toFixed(1)}%</div>
            </div>
          </div>
        </section>
      </div>
    </div>
  )
}
