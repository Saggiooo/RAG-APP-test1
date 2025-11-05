import { create } from 'zustand'
import { api } from '../lib/api.js'

export const useAppStore = create((set, get) => ({
  // progetti
  projects: [],
  selectedProject: null,

  // modelli
  model: 'qwen2.5 7b',
  ragProvider: null,
  setRagProvider: (p) => set({ ragProvider: p }),
  setModel: (m) => set({ model: m }),

  // vista/file
  view: 'chat',
  openedFile: null,
  openFile: (path) => set({ openedFile: path, view: 'file' }),
  closeFile: () => set({ openedFile: null, view: 'chat' }),

  // chat runtime
  messages: [],
  pushMessage: (m) => set((s) => ({ messages: [...s.messages, m] })),

  // archivio chat
  chats: [],                 // elenco chat (title, id, updated_at…)
  currentChatId: null,       // se null = chat “volatile” non salvata

  async loadChats(projectId){
    const list = await api.listChats(projectId)
    set({ chats: list })
  },

  async openChat(chatId){
    const data = await api.getChat(chatId)
    set({
      currentChatId: chatId,
      view: 'chat',
      openedFile: null,
      messages: data.messages || []
    })
  },

  async saveCurrentChat(title = 'Nuova chat'){
    const { selectedProject, currentChatId, messages, model, ragProvider } = get()
    if (!selectedProject) return

    if (!currentChatId){
      // crea nuova chat
      const res = await api.createChat(selectedProject.id, title, model, ragProvider, messages)
      set({ currentChatId: res.id })
    } else {
      // aggiorna esistente
      await api.updateChat(currentChatId, { messages, model, provider: ragProvider, title })
    }
    // ricarica elenco
    await get().loadChats(selectedProject.id)
  },

  startNewChat(){
    set({ messages: [], currentChatId: null, view: 'chat', openedFile: null })
  },

  // modal nuovo progetto
  newProjectOpen: false,
  openNewProject: () => set({ newProjectOpen: true }),
  closeNewProject: () => set({ newProjectOpen: false }),
  saveChatOpen: false,
  openSaveChat: () => set({ saveChatOpen: true }),
  closeSaveChat: () => set({ saveChatOpen: false }),

  

  // set progetti e selezione
  setProjects: (projects) => set({ projects }),
  selectProject: async (project) => {
    set({ selectedProject: project, view: 'chat', openedFile: null, messages: [], currentChatId: null })
    if (project) {
      // carica elenco chat del progetto
      await get().loadChats(project.id)
      // ensure index (se hai il bridge RAG)
      const provider = get().ragProvider
      if (provider){
        try { await api.ragEnsureIndex(provider, project.id) } catch (e) { console.warn(e) }
      }
    }
  },
}))
