import React, { useState } from "react";
import { useAppStore } from "../../store/useAppStore.js";
import UIIcon from '../UIIcon.jsx'

export default function SaveChatModal() {
  const { saveChatOpen, closeSaveChat, saveCurrentChat } = useAppStore();
  const [title, setTitle] = useState("");

  if (!saveChatOpen) return null;

  const handleSave = async () => {
    if (!title.trim()) return;
    await saveCurrentChat(title.trim());
    closeSaveChat();
    setTitle("");
  };

  return (
    <div className="modal-backdrop" onMouseDown={closeSaveChat}>
      <div className="modal-card !w-[380px]" onMouseDown={(event) => event.stopPropagation()}>
        <h2 className="modal-title">Salva conversazione</h2>
        <p className="modal-copy">Assegna un titolo riconoscibile per ritrovarla nel workspace.</p>
        <label className="field-label" htmlFor="chat-title">Titolo</label>
        <input
          id="chat-title"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Titolo della chat"
          className="input"
          autoFocus
          onKeyDown={(event) => event.key === 'Enter' && handleSave()}
        />
        <div className="modal-actions">
          <button className="secondary-btn" onClick={closeSaveChat}>
            Annulla
          </button>
          <button className="primary-btn" onClick={handleSave} disabled={!title.trim()}>
            <UIIcon name="save" size={13} />Salva
          </button>
        </div>
      </div>
    </div>
  );
}
