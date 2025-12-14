import React, { useState, useRef, useEffect } from 'react'
import { useAppStore } from '../../store/useAppStore.js'
import { api } from '../../lib/api.js'
import MarkdownRenderer from '../MarkdownRenderer.jsx'

export default function ChatView() {
  const { selectedProject, model, messages, pushMessage, ragProvider, openSingleMetrics } = useAppStore()
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const endRef = useRef(null)

  // Scroll automatico
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  const send = async () => {
    if (!input.trim()) return
    const msg = input.trim()
    pushMessage({ role: 'user', content: msg })
    setInput('')
    setLoading(true)

    try {
      let res, queryMetrics = null
      if (ragProvider && selectedProject) {
        res = await api.ragQuery(ragProvider, selectedProject.id, msg, 4, model, messages)
        if (res.benchmark) queryMetrics = res.benchmark
      } else {
        res = await api.sendChat({ project_id: selectedProject?.id, model, prompt: msg })
      }
      pushMessage({
        role: 'assistant',
        content: res.answer || '...',
        citations: res.sources || [],
        metrics: queryMetrics 
      })
    } catch (err) {
      pushMessage({ role: 'assistant', content: `[Errore] ${err.message}` })
    } finally {
      setLoading(false)
    }
  }

  return (
    // STRUTTURA FLEXBOX (Layout Fisso)
    <div className="flex flex-col h-full w-full bg-transparent overflow-hidden">
      
      {/* 1. AREA MESSAGGI SCROLLABILE */}
      <div className="flex-1 overflow-y-auto p-4 space-y-6 custom-scrollbar scroll-smooth">
        {messages.map((m, i) => (
          <div key={i} className={`flex flex-col max-w-[85%] ${m.role === 'user' ? 'ml-auto items-end' : 'items-start'}`}>
            
            {/* Bubble Messaggio */}
            <div className={`rounded-2xl px-5 py-3 shadow-sm text-left ${
              m.role === 'user' 
                ? 'bg-blue-600 text-white' 
                : 'bg-white dark:bg-gray-800 text-gray-800 dark:text-gray-100 border border-gray-200 dark:border-gray-700'
            }`}>
              <div className={m.role === 'user' ? 'whitespace-pre-wrap' : ''}>
                {m.role === 'user' ? m.content : <MarkdownRenderer content={m.content} />}
              </div>
              
              {/* Fonti */}
              {m.role === 'assistant' && m.citations?.length > 0 && (
                <div className="mt-4 pt-3 border-t border-gray-200 dark:border-gray-700">
                  <p className="text-[10px] font-bold text-gray-400 mb-2 uppercase tracking-wider">📚 Fonti</p>
                  <div className="flex flex-wrap gap-2">
                    {m.citations.map((src, idx) => (
                      <span key={idx} className="badge flex items-center gap-1 bg-gray-100 dark:bg-gray-900/50 border border-gray-200 dark:border-gray-700 text-xs px-2 py-1 rounded">
                        {src.includes('http') ? '🌍' : '📄'} 
                        <span className="truncate max-w-[150px]">{src}</span>
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
            
            {/* Metriche */}
            {m.metrics && m.role === 'assistant' && (
              <div onClick={() => openSingleMetrics(m.metrics)} className="text-[10px] text-gray-400 mt-1 mr-1 cursor-pointer hover:text-blue-400 select-none">
                ⏱️ {m.metrics.total_latency_sec}s
              </div>
            )}
          </div>
        ))}
        <div ref={endRef} />
      </div>

      {/* 2. AREA INPUT FISSA (Aggiornata con Tema) */}
      <div className="flex-none p-4 bg-panel border-t border-white/10 z-10 shadow-[0_-5px_15px_rgba(0,0,0,0.2)]">
        <div className="flex flex-col items-center gap-2 max-w-4xl mx-auto w-full">
          
          <div className="flex items-center gap-2 w-full relative">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={ragProvider ? "Fai una domanda (es. 'Analizza il bilancio', 'Cerca sul web...')" : "Chat Mock"}
              // USARE bg-soft e text-text
              className="flex-1 pl-5 pr-12 py-4 rounded-full bg-soft border border-transparent focus:border-blue-500 focus:bg-panel outline-none transition-all shadow-inner text-sm text-text placeholder-muted"
              onKeyDown={(e) => e.key === 'Enter' && send()}
            />
            
            <button 
              className={`absolute right-2 p-2 rounded-full transition-all duration-200 ${
                loading || !input.trim() 
                  ? 'bg-transparent text-muted cursor-not-allowed' 
                  : 'bg-userchat text-white hover:scale-105 active:scale-95 shadow-md'
              }`}
              onClick={send} 
              disabled={loading}
            >
              {/* ... icone SVG rimangono uguali ... */}
              {loading ? (
                <svg className="animate-spin h-5 w-5" viewBox="0 0 24 24"><circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle><path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg>
              ) : (
                <svg className="w-5 h-5 transform rotate-90" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8"></path></svg>
              )}
            </button>
          </div>

          <div className="h-4 w-full text-center">
             {loading && (
              <div className="text-xs text-blue-400 font-medium animate-pulse flex items-center justify-center gap-2">
                <span>🧠</span>
                {model?.includes('cloud') ? 'Il Cloud sta elaborando...' : 'L\'Agente sta ragionando...'}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}