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
        // forziamo a usare chiavi pulite (lowercase e underscore)
        const normalized = {}
        for (const [key, val] of Object.entries(res)) {
          const clean = key.toLowerCase().replaceAll('-', '_').trim()
          normalized[clean] = val
        }
        setProviders(normalized)
      } catch (err) {
        console.error('[RAGSelector] errore caricando providers', err)
      } finally {
        setLoading(false)
      }
    })()
  }, [])

  // 🔹 aggiorna modelli in base al provider selezionato
  useEffect(() => {
    if (!ragProvider) {
      setModels([])
      setModel('') // 👈 resetta il vecchio valore
      return
    }

    const modelOptions = {
      chroma_ollama: ['qwen2.5:7b', 'gpt-oss:120b-cloud', 'deepseek-v3.1:671b-cloud'],
      rag_anything: ['qwen2.5:7b', 'gemma2', 'gpt-4o'],
      lightrag: ['qwen2.5 1.5b', 'mistral-lite', 'mixtral'],
      docling: ['qwen2.5:7b', 'gpt-oss:120b-cloud', 'deepseek-v3.1:671b-cloud'], 
      allinone_rag: ['qwen2.5:7b', 'gpt-oss:120b-cloud', 'deepseek-v3.1:671b-cloud'],
      agent_rag: ['qwen2.5:7b', 'deepseek-v3.1:671b-cloud', 'qwen3-vl:235b-cloud'],
      hybrid_rag: [
          'qwen2.5:7b',   // Il "best performer" attuale
          'gemma2:9b',     // Per rimanere in stack Google (con embeddinggemma)
          'mistral:nemo',  // Ottimo compromesso velocità/qualità
          'llama3:8b'      // Il classico standard
      ]
    }


    setModels(modelOptions[ragProvider] || [])
    setModel(modelOptions[ragProvider]?.[0] || '') // 👈 forza aggiornamento
  }, [ragProvider])

  const entries = Object.entries(providers)

  return (
    <div className="flex items-center gap-4">
      {/* Provider selector */}
      <div className="flex items-center gap-2">
        <span className="text-sm text-muted">RAG:</span>
        <select
          className="px-2 py-1 rounded-lg bg-soft outline-none"
          value={ragProvider || ''}
          onChange={(e) => setRagProvider(e.target.value || null)}
        >
          <option value="">—</option>
          {entries.map(([name, info]) => (
            <option key={name} value={name}>
              {name}
              {info?.online === false ? ' (offline)' : ''}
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
          {(!ragProvider || !models.length) && <option value="">—</option>}
          {models.map((m) => (
            <option key={m} value={m}>{m}</option>
          ))}
        </select>
      </div>

      {loading && <span className="text-xs text-muted">…</span>}
    </div>
  )
}
