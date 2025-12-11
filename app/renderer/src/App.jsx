import React, { useEffect } from 'react'
import { useAppStore } from './store/useAppStore.js'
import { api } from './lib/api.js'

import RagEngineSelector from './components/Header/RagEngineSelector.jsx'
import ProjectChips from './components/LeftRail/ProjectChips.jsx'
import FilesTree from './components/LeftRail/FilesTree.jsx'
import ChatsSection from './components/LeftRail/ChatsSection.jsx'
import ChatView from './components/RightPane/ChatView.jsx'
import FileViewer from './components/RightPane/FileViewer.jsx'
import NewProjectModal from './components/Modals/NewProjectModal.jsx'
import SaveChatModal from './components/Modals/SaveChatModal.jsx' // ⬅️ nuovo modal
import IndexingProgressBar from './components/IndexingProgressBar'; // Importa il nuovo componente

export default function App() {
  const { setProjects, selectedProject, selectProject, view, openSaveChat, startNewChat } = useAppStore()

  useEffect(() => {
    (async () => {
      const data = await api.listProjects()
      setProjects(data)
      if (data.length && !selectedProject) selectProject(data[0])
    })()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedProject])

  return (
    <div className="h-screen p-4">
           <IndexingProgressBar />
      <div className="grid grid-cols-[0.42fr_0.58fr] gap-4 h-full">
        {/* LEFT RAIL */}
        <aside className="panel p-4 flex flex-col overflow-hidden">
          <div className="text-3xl font-bold mb-4 flex items-center justify-between">
          <span>RAG Studio</span>

          <button
            onClick={() => {
              const root = document.documentElement
              const isLight = root.classList.toggle('theme-dark2')

              // muovi il pallino subito
              const knob = document.getElementById('theme-knob')
              if (knob) {
                knob.style.transform = isLight ? 'translateX(1.25rem)' : 'translateX(0.25rem)'
              }
            }}
            className="relative inline-flex h-6 w-11 items-center rounded-full transition text-sm"
            style={{ backgroundColor: 'var(--color-ultrasoft)' }}
          >
            <span className="absolute left-1 scale-90">🌙</span>
            <span className="absolute right-1 scale-90">☀️</span>

            <span
              id="theme-knob"
              className="inline-block h-4 w-4 rounded-full bg-white transition-transform duration-300"
              style={{ transform: document.documentElement.classList.contains('theme-dark2') ? 'translateX(1.25rem)' : 'translateX(0.25rem)' }}
            ></span>
          </button>
        </div>



          <ProjectChips />

          <div className="mt-6 overflow-auto pr-2">
            <div>
              <div className="text-xl font-semibold mb-2">
                Cartella
                <span className="text-muted text-sm ml-2">
                  {selectedProject?.folder_path || ''}
                </span>
              </div>
              {selectedProject && <FilesTree projectId={selectedProject.id} />}
            </div>

            <div className="mt-6">
              <div className="text-xl font-semibold mb-2">Chat
              <button className="btn ml-5" onClick={startNewChat}>+ Nuova chat</button>
              </div>
              <ChatsSection />
            </div>
          </div>
        </aside>

        {/* RIGHT PANE */}
        <section className="panel relative p-4 flex flex-col bg-chat"> {/* bg-chat deciso qua */}
          <div className="flex items-center justify-between mb-4">
            <RagEngineSelector />
            <div className="flex items-center gap-2">
              <button className="iconbtn" title="Metrics">📊</button>
              <button
                className="iconbtn"
                title="Salva chat"
                onClick={openSaveChat} // ⬅️ apre il modal invece di prompt()
              >
                💾
              </button>
            </div>
          </div>

          <div className="flex-1 min-h-0">
            {view === 'file' ? <FileViewer /> : <ChatView />}
          </div>
        </section>
      </div>

      {/* Modali */}
      <NewProjectModal />
      <SaveChatModal /> {/* ⬅️ aggiunto qui */}
    </div>
  )
}
