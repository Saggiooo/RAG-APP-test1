import React, { useState } from "react";
import { useAppStore } from "../../store/useAppStore.js";

export default function SaveChatModal() {
  const { saveChatOpen, closeSaveChat, saveCurrentChat } = useAppStore();
  const [title, setTitle] = useState("");

  if (!saveChatOpen) return null;

  const handleSave = async () => {
    if (!title.trim()) return;
    await saveCurrentChat(title.trim());
    closeSaveChat();
    alert(`💾 Chat "${title}" salvata con successo!`);
    setTitle("");
  };

  return (
    <div className="fixed inset-0 flex items-center justify-center bg-black/60 z-50">
      <div className="panel p-6 w-[360px]">
        <h2 className="text-xl font-semibold mb-4">Salva chat</h2>
        <input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Titolo della chat"
          className="w-full px-3 py-2 rounded bg-soft mb-4 outline-none"
        />
        <div className="flex justify-end gap-2">
          <button className="btn" onClick={closeSaveChat}>
            Annulla
          </button>
          <button className="btn" onClick={handleSave}>
            Salva
          </button>
        </div>
      </div>
    </div>
  );
}
