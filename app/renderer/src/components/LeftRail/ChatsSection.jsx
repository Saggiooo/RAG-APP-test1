import React from 'react'
import { useAppStore } from '../../store/useAppStore.js'
import UIIcon from '../UIIcon.jsx'

export default function ChatsSection() {
  const { chats, openChat, currentChatId } = useAppStore()

  return (
    <div className="chat-list">
        {chats.length === 0 && (
          <div className="chat-empty">
            <UIIcon name="archive" size={20} />
            <span>Nessuna conversazione salvata</span>
          </div>
        )}

        {chats.map((c) => (
        <button
          key={c.id}
          onClick={() => openChat(c.id)}
          className={`chat-item ${currentChatId === c.id ? 'is-active' : ''}`}
          title={c.updated_at}
        >
          <div className="chat-title">{c.title || 'Senza titolo'}</div>
          <div className="chat-meta">
            {c.messages_count ? `${c.messages_count} messaggi` : null}
            {c.updated_at && <span>{c.updated_at}</span>}
          </div>
          <div className="chat-tags">
            {(c.pipeline_id || c.provider || c.rag_provider) && (
              <span className="meta-tag">
                <UIIcon name="layers" size={10} /> {c.pipeline_id || c.provider || c.rag_provider}
              </span>
            )}
            {c.model && (
              <span className="meta-tag">
                <UIIcon name="model" size={10} /> {c.model}
              </span>
            )}
          </div>
        </button>
      ))}
    </div>
  )
}
