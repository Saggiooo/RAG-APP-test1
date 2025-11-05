// app/renderer/src/store/useAppStore.js
import { create } from 'zustand'
import { api } from '../lib/api.js'

export const useAppStore = create((set, get) => ({
  // --- stato base ---
  projects: [],
  selectedProject: null,

  model: 'qwen2.5 7b',

  view: 'chat',          // 'chat' | 'file'
  openedFile: null,

  messages: [],          // messaggi della chat corrente (progetto corrente)

  // --- modal "Nuovo progetto" ---
  newProjectOpen: false,
  openNewProject: () => set({ newProjectOpen: true }),
  closeNewProject: () => set({ newProjectOpen: false }),

  // --- RAG provider selezionato (null = mock / endpoint /chat) ---
  ragProvider: null,                 // es. "chroma_ollama"
  setRagProvider: (p) => set({ ragProvider: p }),

  // --- setter vari ---
  setProjects: (projects) => set({ projects }),
  setModel: (m) => set({ model: m }),

  // --- navigazione file/chat ---
  openFile: (path) => set({ openedFile: path, view: 'file' }),
  closeFile: () => set({ openedFile: null, view: 'chat' }),

  // --- chat ---
  pushMessage: (m) => set((s) => ({ messages: [...s.messages, m] })),

  // --- cambio progetto + ensure index sul provider attivo ---
  selectProject: async (project) => {
    // reset view/chat/file alla selezione
    set({ selectedProject: project, view: 'chat', openedFile: null, messages: [] })

    const provider = get().ragProvider
    if (provider && project) {
      try {
        const res = await api.ragEnsureIndex(provider, project.id)
        console.log('[RAG ensure_index]', provider, project.id, res)
      } catch (err) {
        console.error('[RAG ensure_index ERROR]', err)
        // opzionale: potresti pushare un messaggio di sistema in chat
        // set((s)=>({ messages:[...s.messages, {role:'assistant', content:`[RAG] ${err.message}`} ] }))
      }
    }
  },
}))
