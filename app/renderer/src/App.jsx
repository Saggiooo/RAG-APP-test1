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

export default function App() {
  const { setProjects, selectedProject, selectProject, view, openSaveChat } = useAppStore()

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
      <div className="grid grid-cols-[0.42fr_0.58fr] gap-4 h-full">
        {/* LEFT RAIL */}
        <aside className="panel p-4 flex flex-col overflow-hidden">
          <div className="text-3xl font-bold mb-4">RAG Studio</div>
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
              <div className="text-xl font-semibold mb-2">Chat</div>
              <ChatsSection />
            </div>
          </div>
        </aside>

        {/* RIGHT PANE */}
        <section className="panel relative p-4 flex flex-col">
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
