import { create } from 'zustand'
import { api } from '../lib/api.js'

const OPENAI_MODEL_IDS = new Set(['gpt-5.6-luna', 'gpt-5.6-terra', 'gpt-4o-mini'])

const KEY_STORAGE = 'openai-api-key'

// Ordine di persistenza della chiave:
//  1. Electron      -> safeStorage, cifrata dal sistema operativo
//  2. Backend       -> DATA_DIR/settings.json, sopravvive a riavvii e cambio browser
//  3. localStorage  -> copia locale, usata se il backend non risponde
async function readOpenAIKey() {
  if (window.electronAPI?.getOpenAIKey) return (await window.electronAPI.getOpenAIKey()) || ''
  try {
    const { key } = await api.getOpenAIKey()
    if (key) localStorage.setItem(KEY_STORAGE, key)
    else localStorage.removeItem(KEY_STORAGE)
    return key || ''
  } catch (error) {
    console.warn('Backend non raggiungibile: uso la chiave salvata nel browser.', error)
    return localStorage.getItem(KEY_STORAGE) || ''
  }
}

async function persistOpenAIKey(value) {
  if (window.electronAPI?.setOpenAIKey) return window.electronAPI.setOpenAIKey(value)
  if (value) localStorage.setItem(KEY_STORAGE, value)
  else localStorage.removeItem(KEY_STORAGE)
  try {
    return await api.saveOpenAIKey(value)
  } catch (error) {
    console.warn('Chiave salvata solo nel browser: backend non raggiungibile.', error)
    return { configured: Boolean(value) }
  }
}

export const useAppStore = create((set, get) => ({
  // progetti
  projects: [],
  selectedProject: null,

  // modello e pipeline RAG attivi
  model: '',
  ragPipeline: null,

  // Credenziale OpenAI: cifrata con safeStorage in Electron, salvata dal backend in settings.json nel browser.
  openAIKey: '',
  credentialsLoaded: false,
  initializeOpenAIKey: async () => {
    try {
      set({ openAIKey: (await readOpenAIKey()).trim(), credentialsLoaded: true })
    } catch (error) {
      console.error('Impossibile leggere la chiave OpenAI:', error)
      set({ openAIKey: '', credentialsLoaded: true })
    }
  },
  setOpenAIKey: async (value) => {
    const key = String(value || '').trim()
    await persistOpenAIKey(key)
    set((state) => ({
      openAIKey: key,
      model: !key && OPENAI_MODEL_IDS.has(state.model) ? '' : state.model,
    }))
  },

  showSettings: false,
  openSettings: () => set({ showSettings: true, showMetrics: false }),
  closeSettings: () => set({ showSettings: false }),

  // Stato Indicizzazione
  isIndexing: false,
  indexingPipeline: null,
  setIsIndexing: (status, pipeline = null) => set({ isIndexing: status, indexingPipeline: pipeline }),

  // Gestione metriche avanzata
  showMetrics: false,          
  metricsMode: 'global',       // 'global' (media) o 'single' (dettaglio messaggio)
  selectedMetrics: null,       // Dati del singolo messaggio cliccato
  
  // Apre la media globale (tasto in alto)
  openGlobalMetrics: () => set({ showMetrics: true, showSettings: false, metricsMode: 'global', selectedMetrics: null }),
  
  // Apre il dettaglio di un messaggio specifico
  openSingleMetrics: (data) => set({ showMetrics: true, showSettings: false, metricsMode: 'single', selectedMetrics: data }),
  
  closeMetrics: () => set({ showMetrics: false }),
  // -------------------------------------------
  // Toast Notification
  toastData: null, // { type: 'success', title: '...', metrics: {...} }
  setToast: (data) => set({ toastData: data }),
  closeToast: () => set({ toastData: null }),
  // ------------------------------------

  setModel: async (newModel) => {
    const { messages, saveCurrentChat, model } = get()
    if (messages.length > 0 && newModel !== model) {
      const confirmSave = confirm("Vuoi salvare la chat corrente prima di cambiare modello?")
      if (confirmSave) await saveCurrentChat(`Chat (${model})`)
    }
    set({ model: newModel, messages: [], currentChatId: null, selectedMetrics: null })
  },

  setRagPipeline: async (newPipeline) => {
    const { messages, saveCurrentChat, ragPipeline, selectedProject } = get()
    if (messages.length > 0 && newPipeline !== ragPipeline) {
      const confirmSave = confirm("Vuoi salvare la chat corrente prima di cambiare pipeline RAG?")
      if (confirmSave) await saveCurrentChat(`Chat (${ragPipeline})`)
    }
    set({ ragPipeline: newPipeline, messages: [], currentChatId: null, selectedMetrics: null })

    if (selectedProject && newPipeline) {
      set({ isIndexing: true, indexingPipeline: 'tutti' })
      try {
        const res = await api.ragEnsureIndex(newPipeline, selectedProject.id, true)
        if (res.reindexed && res.status?.benchmark) {
          set({ toastData: {
            type: 'success',
            title: 'Tutti gli artifact sono pronti',
            metrics: res.status.benchmark
          }})
        }
      } catch (e) {
        console.warn("Errore indicizzazione:", e)
        set({ toastData: { type: 'error', title: `Preparazione fallita: ${newPipeline}`, metrics: null } })
      } finally {
        set({ isIndexing: false, indexingPipeline: null })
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
  // Streaming: aggiorna l'ultimo messaggio (append token o patch campi)
  appendToLastMessage: (text) => set((s) => {
    if (!s.messages.length) return {}
    const messages = s.messages.slice()
    const last = { ...messages[messages.length - 1] }
    last.content = (last.content || '') + text
    messages[messages.length - 1] = last
    return { messages }
  }),
  patchLastMessage: (patch) => set((s) => {
    if (!s.messages.length) return {}
    const messages = s.messages.slice()
    messages[messages.length - 1] = { ...messages[messages.length - 1], ...patch }
    return { messages }
  }),

  // archivio chat
  chats: [],
  currentChatId: null,
  isDeletingChat: false,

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
      ragPipeline: data.pipeline_id || data.provider || data.rag_provider || get().ragPipeline,
      showMetrics: false // Reset vista metriche
    })
  },

  async saveCurrentChat(title = 'Nuova chat') {
    const { selectedProject, currentChatId, messages, model, ragPipeline } = get()
    if (!selectedProject) return

    if (!currentChatId) {
      const res = await api.createChat(selectedProject.id, title, model, ragPipeline, messages)
      set({ currentChatId: res.id })
    } else {
      await api.updateChat(currentChatId, {
        messages,
        model,
        pipeline_id: ragPipeline,
        title
      })
    }
    await get().loadChats(selectedProject.id)
  },

  async deleteCurrentChat() {
    const { currentChatId, isDeletingChat } = get()
    if (!currentChatId || isDeletingChat) return false

    set({ isDeletingChat: true })
    try {
      await api.deleteChat(currentChatId)
      set((state) => ({
        chats: state.chats.filter((chat) => chat.id !== currentChatId),
        currentChatId: null,
        messages: [],
        view: 'chat',
        openedFile: null,
        showMetrics: false,
        selectedMetrics: null,
        toastData: { type: 'success', title: 'Conversazione eliminata', metrics: null },
      }))
      return true
    } catch (error) {
      console.error('Errore eliminazione conversazione:', error)
      set({ toastData: { type: 'error', title: 'Impossibile eliminare la conversazione', metrics: null } })
      return false
    } finally {
      set({ isDeletingChat: false })
    }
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
      showMetrics: false,
      toastData: null
    })
    
    if (project) {
      await get().loadChats(project.id)
      const pipeline = get().ragPipeline
      
      if (pipeline) {
        set({ isIndexing: true, indexingPipeline: 'tutti' })
        try {
          const res = await api.ragEnsureIndex(pipeline, project.id, true)
          
          // Se 'reindexed' è true, il motore multi-pipeline ha aggiornato gli artifact
          // E se c'è 'status.benchmark', abbiamo i dati da mostrare
          if (res.reindexed && res.status?.benchmark) {
            set({ toastData: {
              type: 'success',
              title: `Tutti gli artifact aggiornati (${res.status.processed} file)`,
              metrics: res.status.benchmark
            }})
          }

        } catch (e) {
          console.warn("Errore indicizzazione:", e)
          // Opzionale: Toast di errore
          set({ toastData: { type: 'error', title: 'Errore Indicizzazione', metrics: null } })
        } finally {
          set({ isIndexing: false, indexingPipeline: null })
        }
      }
    }
  },
}))
