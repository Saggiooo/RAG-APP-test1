import { create } from 'zustand'
import { api } from '../lib/api.js'

export const useAppStore = create((set, get) => ({
  // progetti
  projects: [],
  selectedProject: null,

  // modello e RAG attivi
  model: 'qwen2.5 7b',
  ragProvider: null,

  // --- DA AGGIUNGERE: Stato Indicizzazione ---
  isIndexing: false,
  indexingProvider: null,
  setIsIndexing: (status, provider = null) => set({ isIndexing: status, indexingProvider: provider }),
  // -------------------------------------------

  setModel: async (newModel) => {
    const { messages, saveCurrentChat, model } = get()
    if (messages.length > 0 && newModel !== model) {
      const confirmSave = confirm("Vuoi salvare la chat corrente prima di cambiare modello?")
      if (confirmSave) await saveCurrentChat(`Chat (${model})`)
    }
    set({ model: newModel, messages: [], currentChatId: null })
  },

  setRagProvider: async (newProvider) => {
    const { messages, saveCurrentChat, ragProvider, selectedProject } = get()
    
    // 1. Logica salvataggio chat (già presente)
    if (messages.length > 0 && newProvider !== ragProvider) {
      const confirmSave = confirm("Vuoi salvare la chat corrente prima di cambiare RAG?")
      if (confirmSave) await saveCurrentChat(`Chat (${ragProvider})`)
    }

    // 2. Aggiorna lo stato
    set({ ragProvider: newProvider, messages: [], currentChatId: null })

    // 3. --- NUOVA PARTE: Avvia indicizzazione se c'è un progetto attivo ---
    if (selectedProject && newProvider) {
      set({ isIndexing: true, indexingProvider: newProvider }) // <--- ATTIVA BARRA
      try {
        await api.ragEnsureIndex(newProvider, selectedProject.id)
      } catch (e) {
        console.warn("Errore indicizzazione al cambio provider:", e)
      } finally {
        set({ isIndexing: false, indexingProvider: null }) // <--- DISATTIVA BARRA
      }
    }
  },

  // vista/file
  view: 'chat',
  openedFile: null,
  openFile: (path) => set({ openedFile: path, view: 'file' }),
  closeFile: () => set({ openedFile: null, view: 'chat' }),

  // chat runtime
  messages: [],
  pushMessage: (m) => set((s) => ({ messages: [...s.messages, m] })),

  // archivio chat
  chats: [],                 
  currentChatId: null,       

  async loadChats(projectId) {
    const list = await api.listChats(projectId)
    set({ chats: list })
  },

  async openChat(chatId) {
    const data = await api.getChat(chatId)
    set({
      currentChatId: chatId,
      view: 'chat',
      openedFile: null,
      messages: data.messages || [],
      model: data.model || get().model,
      ragProvider: data.rag_provider || get().ragProvider
    })
  },

  async saveCurrentChat(title = 'Nuova chat') {
    const { selectedProject, currentChatId, messages, model, ragProvider } = get()
    if (!selectedProject) return

    if (!currentChatId) {
      // crea nuova chat
      const res = await api.createChat(selectedProject.id, title, model, ragProvider, messages)
      set({ currentChatId: res.id })
    } else {
      // aggiorna esistente
      await api.updateChat(currentChatId, {
        messages,
        model,
        provider: ragProvider,
        title
      })
    }
    await get().loadChats(selectedProject.id)
  },

  startNewChat() {
    set({ messages: [], currentChatId: null, view: 'chat', openedFile: null })
  },

  // modal nuovo progetto
  newProjectOpen: false,
  openNewProject: () => set({ newProjectOpen: true }),
  closeNewProject: () => set({ newProjectOpen: false }),
  saveChatOpen: false,
  openSaveChat: () => set({ saveChatOpen: true }),
  closeSaveChat: () => set({ saveChatOpen: false }),

  // progetti
  setProjects: (projects) => set({ projects }),

  async selectProject(project) {
    set({
      selectedProject: project,
      view: 'chat',
      openedFile: null,
      messages: [],
      currentChatId: null
    })
    
    if (project) {
      await get().loadChats(project.id)
      const provider = get().ragProvider
      
      if (provider) {
        // --- ATTIVA LA BARRA ---
        set({ isIndexing: true, indexingProvider: provider }) 
        try {
          await api.ragEnsureIndex(provider, project.id)
        } catch (e) {
          console.warn("Errore indicizzazione automatica:", e)
        } finally {
          // --- DISATTIVA LA BARRA ---
          set({ isIndexing: false, indexingProvider: null })
        }
      }
    }
  },
}))
