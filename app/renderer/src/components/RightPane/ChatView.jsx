import React, { useState } from 'react'
import { useAppStore } from '../../store/useAppStore.js'
import { api } from '../../lib/api.js'

export default function ChatView() {
  // 1. Estraiamo anche setLastBenchmark dallo store
  const { selectedProject, model, messages, pushMessage, ragProvider, setLastBenchmark } = useAppStore()
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)

  const send = async () => {
    if (!input.trim()) return
    const msg = input.trim()
    
    // Aggiungi subito il messaggio dell'utente alla UI
    pushMessage({ role: 'user', content: msg })
    setInput('')
    setLoading(true)

    try {
      let res
      if (ragProvider && selectedProject) {
        // 🔹 Query verso provider RAG con modello scelto e storico
        res = await api.ragQuery(
          ragProvider, 
          selectedProject.id, 
          msg, 
          4, 
          model, 
          messages 
        )

        // 📊 2. CATTURA METRICHE: Se il backend manda benchmark, salvalo nello store
        if (res.benchmark) {
          setLastBenchmark(res.benchmark)
        }

      } else {
        // 🔹 Fallback mock (non RAG)
        res = await api.sendChat({ project_id: selectedProject?.id, model, prompt: msg })
      }

      pushMessage({
        role: 'assistant',
        content: res.answer || '[Nessuna risposta dal modello]',
        citations: res.citations || []
      })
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
      {/* area messaggi */}
      <div className="flex-1 overflow-auto space-y-4 pr-2">
        {messages.map((m, i) => (
          <div key={i} className={`max-w-[70%] ${m.role === 'user' ? 'ml-auto text-right' : ''}`}>
            <div className={`rounded-2xl px-4 py-2 inline-block ${m.role === 'user' ? 'bg-userchat' : 'bg-soft'}`}>
              {m.content}
            </div>
            {m.citations?.length ? (
              <div className="mt-2 flex gap-2 flex-wrap justify-end">
                {m.citations.map((c, j) => (
                  <span key={j} className="badge">{typeof c === 'string' ? c : c.file || ''}</span>
                ))}
              </div>
            ) : null}
          </div>
        ))}
      </div>

      {/* input */}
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

        {/* 👇 Messaggio “sta pensando…” */}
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