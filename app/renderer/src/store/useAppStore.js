import { create } from 'zustand'

export const useAppStore = create((set)=>({
  projects: [],
  selectedProject: null,
  model: 'qwen2.5 7b',
  view: 'chat', // 'chat' | 'file'
  openedFile: null,
  messages: [],
  // ⬇️ stato per il modal
  newProjectOpen: false,
  openNewProject: ()=>set({ newProjectOpen: true }),
  closeNewProject: ()=>set({ newProjectOpen: false }),

  setProjects: (p)=>set({projects:p}),
  selectProject: (p)=>set({selectedProject:p, view:'chat', openedFile:null, messages:[]}),
  setModel: (m)=>set({model:m}),
  openFile: (path)=>set({openedFile:path, view:'file'}),
  closeFile: ()=>set({openedFile:null, view:'chat'}),
  pushMessage: (m)=>set((s)=>({messages:[...s.messages, m]}))
}))
