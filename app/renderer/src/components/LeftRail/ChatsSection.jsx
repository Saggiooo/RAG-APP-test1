import React from 'react'
import { useAppStore } from '../../store/useAppStore.js'

export default function ChatsSection() {
  const { chats, openChat, startNewChat, currentChatId } = useAppStore()

  return (
    <div className="space-y-2">
      <div className="mt-2 flex flex-col gap-2">
        {chats.length === 0 && (
          <div className="text-muted text-sm">Nessuna chat salvata</div>
        )}

        {chats.map((c, i) => (
        <button
          key={c.id}
          onClick={() => openChat(c.id)}
          className={`text-left rounded-xl px-3 py-2 hover:bg-white/5 transition w-full ${
            currentChatId === c.id ? 'bg-soft ring-0 ring-white/20' : ''
          } ${i !== chats.length - 1 ? 'border-b border-white/5' : ''}`}
          title={c.updated_at}
        >
          <div className="font-medium truncate">{c.title || 'Senza titolo'}</div>
          <div className="text-xs text-muted flex items-center gap-2 mt-1">
            {c.messages_count ? `${c.messages_count} messaggi` : null}
            {c.updated_at && <span>• {c.updated_at}</span>}
          </div>
          <div className="flex gap-2 mt-2 flex-wrap">
            {c.rag_provider && (
              <span className="badge bg-chipBlue/50 text-xs">
                🧠 {c.rag_provider}
              </span>
            )}
            {c.model && (
              <span className="badge bg-chatusedmodel text-xs">
                🤖 {c.model}
              </span>
            )}
          </div>
        </button>
      ))}

      </div>
    </div>
  )
}
