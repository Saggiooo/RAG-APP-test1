import React, { useEffect, useState } from 'react'
import { api } from '../../lib/api.js'
import { useAppStore } from '../../store/useAppStore.js'
import UIIcon from '../UIIcon.jsx'

const FALLBACK_PIPELINES = [
  { id: 'dense_naive', label: 'Dense Naive', description: 'Dense retrieval baseline' },
  { id: 'hybrid_rrf', label: 'Hybrid RRF', description: 'Dense + BM25 + RRF' },
  { id: 'hybrid_reranked', label: 'Hybrid + Reranker', description: 'Hybrid con cross-encoder' },
  { id: 'agentic_iterative', label: 'Agentic Iterative', description: 'Decomposizione e ciclo correttivo' },
  { id: 'adaptive_selective', label: 'Adaptive Selective', description: 'Router query/evidence-aware' },
  { id: 'escalation_cascade', label: 'Escalation Cascade', description: 'Sale di livello solo se l\'evidenza è insufficiente' },
  { id: 'selective_multimodal', label: 'Selective Multimodal Adaptive-k', description: 'Escalation visuale selettiva' },
]

const OPENAI_MODELS = [
  { id: 'gpt-5.6-luna', label: 'GPT Luna' },
  { id: 'gpt-5.6-terra', label: 'GPT Terra' },
  { id: 'gpt-4o-mini', label: 'GPT-4o mini' },
]

export default function RagEngineSelector() {
  const {
    ragPipeline,
    setRagPipeline,
    model,
    setModel,
    selectedProject,
    isIndexing,
    openAIKey,
  } = useAppStore()
  const [pipelines, setPipelines] = useState([])
  const [models, setModels] = useState([])
  const [loading, setLoading] = useState(true)
  const availableModelIds = [
    ...models,
    ...(openAIKey ? OPENAI_MODELS.map((item) => item.id) : []),
  ]

  // Carica pipeline dichiarate dal motore + modelli generativi validati da Ollama
  useEffect(() => {
    if (isIndexing) return
    setLoading(true)
    void (async () => {
      try {
        const [pipelineRes, modelRes] = await Promise.all([
          api.ragPipelines(selectedProject?.id).catch(() => ({ pipelines: FALLBACK_PIPELINES })),
          api.listModels().catch(() => ({ models: [], ollama_online: false })),
        ])
        setPipelines(pipelineRes.pipelines?.length ? pipelineRes.pipelines : FALLBACK_PIPELINES)

        setModels(modelRes.ollama_online ? (modelRes.models || []) : [])
      } catch (err) {
        console.error('[RAGSelector] errore inizializzazione', err)
        setModels([])
      } finally {
        setLoading(false)
      }
    })()
  }, [selectedProject?.id, isIndexing])

  // Alla selezione di una pipeline, assicura un modello valido selezionato
  useEffect(() => {
    if (!ragPipeline) { setModel(''); return }
    if (loading) return
    if (!model || !availableModelIds.includes(model)) setModel(availableModelIds[0] || '')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ragPipeline, models, loading, openAIKey])

  const localModels = models.filter((name) => !name.endsWith('-cloud'))
  const cloudModels = models.filter((name) => name.endsWith('-cloud'))

  return (
    <div className="pipeline-controls">
      <div className="control-group">
        <label className="control-label" htmlFor="pipeline-select">Pipeline</label>
        <div className="select-wrap">
          <select id="pipeline-select" className="control-select pipeline" value={ragPipeline || ''} onChange={(e) => setRagPipeline(e.target.value || null)}>
            <option value="">Seleziona pipeline</option>
            {pipelines.map((pipeline) => (
              <option key={pipeline.id} value={pipeline.id} title={pipeline.description}>
                {pipeline.label || pipeline.id}
                {pipeline.ready === false ? ' · prepara' : ''}
                {pipeline.benchmark_only ? ' · baseline' : ''}
              </option>
            ))}
          </select>
          <UIIcon name="chevronDown" size={13} />
        </div>
      </div>

      <div className="control-group">
        <label className="control-label" htmlFor="model-select">Modello</label>
        <div className="select-wrap">
          <select id="model-select" className="control-select" value={model} onChange={(e) => setModel(e.target.value)} disabled={!ragPipeline}>
            {(!ragPipeline || !availableModelIds.length) && <option value="">Nessun modello</option>}
            {localModels.length > 0 && (
              <optgroup label="Locali">
                {localModels.map((m) => <option key={m} value={m}>{m}</option>)}
              </optgroup>
            )}
            {cloudModels.length > 0 && (
              <optgroup label="Ollama Cloud">
                {cloudModels.map((m) => <option key={m} value={m}>{m}</option>)}
              </optgroup>
            )}
            {openAIKey && (
              <optgroup label="OpenAI">
                {OPENAI_MODELS.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
              </optgroup>
            )}
          </select>
          <UIIcon name="chevronDown" size={13} />
        </div>
      </div>

      {loading && <span className="thinking-dot mt-[11px]" title="Caricamento modelli" />}
    </div>
  )
}
