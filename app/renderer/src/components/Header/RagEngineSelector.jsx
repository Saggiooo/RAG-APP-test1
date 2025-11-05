import React, { useEffect, useState } from 'react'
import { api } from '../../lib/api.js'
import { useAppStore } from '../../store/useAppStore.js'

export default function RagEngineSelector() {
  const { ragProvider, setRagProvider, model, setModel } = useAppStore()
  const [providers, setProviders] = useState({})
  const [models, setModels] = useState([])
  const [loading, setLoading] = useState(true)

  // 🔹 carica lista provider RAG
  useEffect(() => {
    (async () => {
      try {
        const res = await api.ragProviders()
        setProviders(res)
      } finally {
        setLoading(false)
      }
    })()
  }, [])

  // 🔹 aggiorna modelli disponibili in base al provider selezionato
  useEffect(() => {
    if (!ragProvider) {
      setModels([])
      return
    }

    // mock: in futuro puoi leggerli via API
    const modelOptions = {
      chroma_ollama: ['qwen2.5 7b', 'llama3', 'mistral 7b'],
      rag_anything: ['phi3-mini', 'gemma2', 'gpt-4o'],
      lightrag: ['qwen2.5 1.5b', 'mistral-lite', 'mixtral'],
    }

    setModels(modelOptions[ragProvider] || [])
  }, [ragProvider])

  const entries = Object.entries(providers)

  return (
    <div className="flex items-center gap-4">
      {/* RAG provider selector */}
      <div className="flex items-center gap-2">
        <span className="text-sm text-muted">RAG:</span>
        <select
          className="px-2 py-1 rounded-lg bg-soft outline-none"
          value={ragProvider || ''}
          onChange={(e) => setRagProvider(e.target.value || null)}
        >
          <option value="">(mock)</option>
          {entries.map(([name, info]) => (
            <option key={name} value={name}>
              {name}
              {!info.online ? ' (offline)' : ''}
            </option>
          ))}
        </select>
      </div>

      {/* Model selector */}
      <div className="flex items-center gap-2">
        <span className="text-sm text-muted">Model:</span>
        <select
          className="px-2 py-1 rounded-lg bg-soft outline-none"
          value={model}
          onChange={(e) => setModel(e.target.value)}
          disabled={!ragProvider}
        >
          {(!ragProvider || !models.length) && (
            <option value="">—</option>
          )}
          {models.map((m) => (
            <option key={m} value={m}>{m}</option>
          ))}
        </select>
      </div>

      {loading && <span className="text-xs text-muted">…</span>}
    </div>
  )
}
