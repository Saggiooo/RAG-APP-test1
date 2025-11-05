import React from 'react'
import { useAppStore } from '../../store/useAppStore.js'

export default function ChatsSection(){
  const { chats, openChat, startNewChat, currentChatId } = useAppStore()

  return (
    <div className="space-y-2">
      <button className="btn" onClick={startNewChat}>+ Nuova chat</button>
      <div className="mt-2 flex flex-col gap-2">
        {chats.length === 0 && (
          <div className="text-muted text-sm">Nessuna chat salvata</div>
        )}
        {chats.map(c => (
          <button
            key={c.id}
            onClick={()=>openChat(c.id)}
            className={`text-left rounded-xl px-3 py-2 hover:bg-white/5 transition ${currentChatId===c.id ? 'ring-2 ring-white/20' : ''}`}
            title={c.updated_at}
          >
            <div className="font-medium">{c.title || 'Senza titolo'}</div>
            <div className="text-xs text-muted">
              {c.messages_count || 0} messaggi • {c.updated_at}
            </div>
          </button>
        ))}
      </div>
    </div>
  )
}
