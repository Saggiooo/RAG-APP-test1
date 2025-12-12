import React, { useState } from 'react'
import { useAppStore } from '../../store/useAppStore.js'
import { api } from '../../lib/api.js'

import MarkdownRenderer from '../MarkdownRenderer.jsx'

export default function ChatView() {
  const { selectedProject, model, messages, pushMessage, ragProvider, openSingleMetrics } = useAppStore()
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)

  const send = async () => {
    if (!input.trim()) return
    const msg = input.trim()
    pushMessage({ role: 'user', content: msg })
    setInput('')
    setLoading(true)

    try {
      let res
      let queryMetrics = null 

      if (ragProvider && selectedProject) {
        res = await api.ragQuery(
          ragProvider, 
          selectedProject.id, 
          msg, 
          4, 
          model, 
          messages 
        )

        // Se arriva il benchmark, apri subito il pannello laterale col dettaglio
        if (res.benchmark) {
          queryMetrics = res.benchmark
          openSingleMetrics(res.benchmark) // 👈 APERTURA AUTOMATICA (Opzionale, molto figo)
        }

      } else {
        res = await api.sendChat({ project_id: selectedProject?.id, model, prompt: msg })
      }

      const aiMsg = {
        role: 'assistant',
        content: res.answer || '[Nessuna risposta dal modello]',
        citations: res.citations || [],
        metrics: queryMetrics 
      }

      pushMessage(aiMsg)

    } catch (err) {
      console.error(err)
      pushMessage({
        role: 'assistant',
        content: `[Errore] ${err.message}`,
      })
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="h-full flex flex-col">
      <div className="flex-1 overflow-auto space-y-4 pr-2">
        {messages.map((m, i) => (
          <div key={i} className={`max-w-[70%] ${m.role === 'user' ? 'ml-auto text-right' : ''}`}>
            <div className={`rounded-2xl px-4 py-2 inline-block text-left ${m.role === 'user' ? 'bg-userchat text-white' : 'bg-soft text-gray-800 dark:text-gray-100'}`}>
              {/* Se è l'utente, spesso è solo testo, ma possiamo renderizzare anche quello */}
              {m.role === 'user' ? (
                <div className="whitespace-pre-wrap">{m.content}</div>
              ) : (
                <MarkdownRenderer content={m.content} />
              )}
            </div>
            
            {m.citations?.length ? (
              <div className="mt-2 flex gap-2 flex-wrap justify-end">
                {m.citations.map((c, j) => (
                  <span key={j} className="badge">{typeof c === 'string' ? c : c.file || ''}</span>
                ))}
              </div>
            ) : null}

            {/* 👇 METRICHE CLICCABILI 👇 */}
            {m.metrics && m.role === 'assistant' && (
              <div 
                className="text-[10px] text-muted mt-1 opacity-70 text-right cursor-pointer hover:text-blue-400 hover:underline transition-colors flex justify-end items-center gap-1"
                onClick={() => openSingleMetrics(m.metrics)} // 👈 APRE IL DETTAGLIO DI QUESTO MESSAGGIO
                title="Clicca per vedere i dettagli delle prestazioni"
              >
                <span>⏱️ {m.metrics.total_latency_sec}s</span>
                <span>|</span>
                <span>🧠 {m.metrics.ram_usage_mb}MB</span>
              </div>
            )}
          </div>
        ))}
      </div>

      <div className="mt-4 flex flex-col items-center gap-2">
        <div className="flex items-center gap-2 w-full">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={ragProvider ? "Fai una domanda sul progetto (RAG attivo)" : "Fai una domanda (mock)"}
            className="flex-1 px-4 py-3 rounded-full bg-soft outline-none"
            onKeyDown={(e) => e.key === 'Enter' && send()}
          />
          <button className="btn" onClick={send} disabled={loading}>
            {loading ? '...' : 'Invia'}
          </button>
        </div>

        {loading && (
          <div className="text-sm text-muted italic mt-1 text-center animate-pulse">
            {model?.includes('cloud')
              ? '💭 Il modello cloud sta pensando...'
              : '🤔 Sto elaborando...'}
          </div>
        )}
      </div>
    </div>
  )
}