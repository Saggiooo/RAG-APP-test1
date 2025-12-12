import { create } from 'zustand'
import { api } from '../lib/api.js'

export const useAppStore = create((set, get) => ({
  // progetti
  projects: [],
  selectedProject: null,

  // modello e RAG attivi
  model: 'qwen2.5 7b',
  ragProvider: null,

  // Stato Indicizzazione
  isIndexing: false,
  indexingProvider: null,
  setIsIndexing: (status, provider = null) => set({ isIndexing: status, indexingProvider: provider }),

  // --- 📊 NUOVO: Gestione Metriche Avanzata ---
  showMetrics: false,          
  metricsMode: 'global',       // 'global' (media) o 'single' (dettaglio messaggio)
  selectedMetrics: null,       // Dati del singolo messaggio cliccato
  
  // Apre la media globale (tasto in alto)
  openGlobalMetrics: () => set({ showMetrics: true, metricsMode: 'global', selectedMetrics: null }),
  
  // Apre il dettaglio di un messaggio specifico
  openSingleMetrics: (data) => set({ showMetrics: true, metricsMode: 'single', selectedMetrics: data }),
  
  closeMetrics: () => set({ showMetrics: false }),
  // -------------------------------------------

  setModel: async (newModel) => {
    const { messages, saveCurrentChat, model } = get()
    if (messages.length > 0 && newModel !== model) {
      const confirmSave = confirm("Vuoi salvare la chat corrente prima di cambiare modello?")
      if (confirmSave) await saveCurrentChat(`Chat (${model})`)
    }
    set({ model: newModel, messages: [], currentChatId: null, selectedMetrics: null })
  },

  setRagProvider: async (newProvider) => {
    const { messages, saveCurrentChat, ragProvider, selectedProject } = get()
    if (messages.length > 0 && newProvider !== ragProvider) {
      const confirmSave = confirm("Vuoi salvare la chat corrente prima di cambiare RAG?")
      if (confirmSave) await saveCurrentChat(`Chat (${ragProvider})`)
    }
    set({ ragProvider: newProvider, messages: [], currentChatId: null, selectedMetrics: null })

    if (selectedProject && newProvider) {
      set({ isIndexing: true, indexingProvider: newProvider }) 
      try {
        await api.ragEnsureIndex(newProvider, selectedProject.id)
      } catch (e) {
        console.warn("Errore indicizzazione:", e)
      } finally {
        set({ isIndexing: false, indexingProvider: null })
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
      ragProvider: data.rag_provider || get().ragProvider,
      showMetrics: false // Reset vista metriche
    })
  },

  async saveCurrentChat(title = 'Nuova chat') {
    const { selectedProject, currentChatId, messages, model, ragProvider } = get()
    if (!selectedProject) return

    if (!currentChatId) {
      const res = await api.createChat(selectedProject.id, title, model, ragProvider, messages)
      set({ currentChatId: res.id })
    } else {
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
    set({ messages: [], currentChatId: null, view: 'chat', openedFile: null, showMetrics: false })
  },

  // Modali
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
      currentChatId: null,
      showMetrics: false
    })
    
    if (project) {
      await get().loadChats(project.id)
      const provider = get().ragProvider
      
      if (provider) {
        set({ isIndexing: true, indexingProvider: provider }) 
        try {
          await api.ragEnsureIndex(provider, project.id)
        } catch (e) {
          console.warn("Errore indicizzazione automatica:", e)
        } finally {
          set({ isIndexing: false, indexingProvider: null })
        }
      }
    }
  },
}))