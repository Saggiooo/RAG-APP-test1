import React, { useEffect, useRef, useState } from 'react'
import { useAppStore } from '../../store/useAppStore.js'
import { api } from '../../lib/api.js'
import MarkdownRenderer from '../MarkdownRenderer.jsx'
import UIIcon, { BrandMark } from '../UIIcon.jsx'

const suggestions = [
  { icon: 'search', text: 'Trova le evidenze più rilevanti nei documenti' },
  { icon: 'book', text: 'Riassumi i concetti principali con le fonti' },
  { icon: 'rerank', text: 'Confronta le posizioni espresse nei file' },
  { icon: 'spark', text: 'Evidenzia lacune o informazioni discordanti' },
]

export default function ChatView() {
  const { selectedProject, model, openAIKey, messages, pushMessage, appendToLastMessage, patchLastMessage, ragPipeline, openSingleMetrics, openFile } = useAppStore()
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const endRef = useRef(null)

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  const send = async () => {
    if (!input.trim() || loading) return
    const msg = input.trim()

    if (!ragPipeline || !selectedProject) {
      pushMessage({ role: 'user', content: msg })
      pushMessage({ role: 'assistant', content: 'Seleziona un progetto e una pipeline RAG per iniziare.' })
      setInput('')
      return
    }

    const history = messages
    pushMessage({ role: 'user', content: msg })
    setInput('')
    setLoading(true)
    pushMessage({ role: 'assistant', content: '', citations: [], metrics: null })

    await api.ragQueryStream(ragPipeline, selectedProject.id, msg, model, history, openAIKey, {
      onMeta: (meta) => patchLastMessage({ citations: meta.citations || meta.sources || [], pipeline: meta.pipeline, route: meta.route }),
      onDelta: (text) => appendToLastMessage(text),
      // La cascata sale di livello dopo un rifiuto: la nuova risposta sostituisce la precedente.
      onReset: () => patchLastMessage({ content: '', citations: [] }),
      onDone: (benchmark) => patchLastMessage({ metrics: benchmark || null }),
      onError: (err) => appendToLastMessage(`\n[Errore] ${err.message}`),
    })

    setLoading(false)
  }

  return (
    <div className="chat-view">
      <div className="message-scroll custom-scrollbar">
        {messages.length === 0 ? (
          <div className="welcome-state">
            <div className="welcome-mark"><BrandMark className="h-9 w-9" /></div>
            <p className="welcome-eyebrow">Research console</p>
            <h2 className="welcome-title">Interroga la tua conoscenza, con prove.</h2>
            <p className="welcome-copy">
              Esplora i documenti del workspace, confronta le fonti e ottieni risposte tracciabili attraverso la pipeline RAG selezionata.
            </p>
            <div className="suggestion-grid">
              {suggestions.map((item) => (
                <button key={item.text} className="suggestion-card" onClick={() => setInput(item.text)}>
                  <UIIcon name={item.icon} size={15} />
                  <span>{item.text}</span>
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="message-stack">
            {messages.map((message, index) => {
              const isUser = message.role === 'user'
              return (
                <div key={index} className={`message-row ${isUser ? 'is-user' : 'is-assistant'}`}>
                  <div className="message-role">
                    <UIIcon name={isUser ? 'arrowUp' : 'spark'} size={10} />
                    {isUser ? 'Tu' : 'Studio'}
                  </div>
                  <div className="message-bubble">
                    <div className={isUser ? 'whitespace-pre-wrap' : ''}>
                      {isUser
                        ? message.content
                        : <MarkdownRenderer content={message.content || (loading && index === messages.length - 1 ? '▍' : '…')} />}
                    </div>

                    {!isUser && message.citations?.length > 0 && (
                      <div className="sources-block">
                        <div className="sources-label"><UIIcon name="book" size={11} />Fonti</div>
                        <div className="source-list">
                          {message.citations.map((source, sourceIndex) => {
                            const citation = typeof source === 'string' ? { source } : source
                            const label = `${citation.citation_id ? `[${citation.citation_id}] ` : ''}${citation.source || 'Fonte'}${citation.page ? ` · p. ${citation.page}` : ''}`
                            const icon = String(citation.source || '').includes('http') ? 'globe' : citation.modality === 'visual_page' ? 'image' : 'document'
                            return (
                              <button
                                key={citation.chunk_id || sourceIndex}
                                type="button"
                                onClick={() => citation.path && openFile(citation.path)}
                                disabled={!citation.path}
                                title={citation.section || citation.source}
                                className="source-chip"
                              >
                                <UIIcon name={icon} size={11} />
                                <span className="truncate">{label}</span>
                              </button>
                            )
                          })}
                        </div>
                      </div>
                    )}
                  </div>

                  {message.metrics && !isUser && (
                    <button onClick={() => openSingleMetrics(message.metrics)} className="message-metric">
                      <UIIcon name="clock" size={10} />{message.metrics.total_latency_sec}s
                    </button>
                  )}
                </div>
              )
            })}
            <div ref={endRef} />
          </div>
        )}
      </div>

      <div className="composer-shell">
        <div className="composer">
          <div className="composer-box">
            <UIIcon name="spark" size={15} className="text-muted" />
            <input
              value={input}
              onChange={(event) => setInput(event.target.value)}
              placeholder={ragPipeline ? 'Chiedi qualcosa ai tuoi documenti…' : 'Seleziona una pipeline per iniziare'}
              className="composer-input"
              onKeyDown={(event) => event.key === 'Enter' && send()}
            />
            <button className="send-btn" onClick={send} disabled={loading || !input.trim()} aria-label="Invia messaggio">
              <UIIcon name={loading ? 'refresh' : 'arrowUp'} size={16} className={loading ? 'animate-spin' : ''} strokeWidth={2} />
            </button>
          </div>
          <div className="composer-footer">
            {loading ? (
              <span className="thinking-indicator"><span className="thinking-dot" />{model?.includes('cloud') ? 'Elaborazione cloud' : 'Analisi delle evidenze'}</span>
            ) : (
              <span>Le risposte possono contenere errori. Verifica sempre le fonti.</span>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
