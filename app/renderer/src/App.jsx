import React, { useEffect } from 'react'
import { useAppStore } from './store/useAppStore.js'
import { api } from './lib/api.js'

import RagEngineSelector from './components/Header/RagEngineSelector.jsx'
import ProjectChips from './components/LeftRail/ProjectChips.jsx'
import FilesTree from './components/LeftRail/FilesTree.jsx'
import ChatsSection from './components/LeftRail/ChatsSection.jsx'
import MetricsPanel from './components/LeftRail/MetricsPanel.jsx' 
import ChatView from './components/RightPane/ChatView.jsx'
import FileViewer from './components/RightPane/FileViewer.jsx'
import NewProjectModal from './components/Modals/NewProjectModal.jsx'
import SaveChatModal from './components/Modals/SaveChatModal.jsx'
import IndexingProgressBar from './components/IndexingProgressBar'
import ToastNotification from './components/ToastNotification'
import SettingsPanel from './components/LeftRail/SettingsPanel.jsx'

export default function App() {
  const { setProjects, selectedProject, selectProject, view, openSaveChat, startNewChat, showMetrics, openGlobalMetrics, theme, showSettings, openSettings } = useAppStore()

  useEffect(() => {
    (async () => {
      const data = await api.listProjects()
      setProjects(data)
      if (data.length && !selectedProject) selectProject(data[0])
    })()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedProject])

  return (
    // 1. APPLICA IL TEMA DINAMICO QUI (className={theme})
    <div className={`${theme} h-screen w-screen bg-bg text-text overflow-hidden flex flex-col font-sans transition-colors duration-500`}>
      
      <IndexingProgressBar />
      <ToastNotification />

      <div className="flex-1 grid grid-cols-[0.42fr_0.58fr] gap-4 p-4 h-full min-h-0">
        
        {/* --- SINISTRA (Logic switch) --- */}
        <aside className="panel flex flex-col overflow-hidden h-full">
          {showSettings ? (
             // CASO 1: IMPOSTAZIONI APERTE
             <SettingsPanel />
          ) : showMetrics ? (
             // CASO 2: METRICHE APERTE
             <div className="flex-1 overflow-hidden h-full px-4 py-2">
                <MetricsPanel />
             </div>
          ) : (
             // CASO 3: NAVIGAZIONE STANDARD (File + Chat)
             <div className="flex flex-col h-full overflow-hidden p-4">
                {/* ... codice esistente Header Sinistro ... */}
                <div className="flex-none mb-4">
                  <div className="text-2xl font-bold flex items-center justify-between mb-4 text-text">
                    <span className="tracking-tight">RAG Studio</span>
                  </div>
                  <ProjectChips />
                </div>

                <div className="flex-1 overflow-y-auto pr-2 custom-scrollbar space-y-6">
                  <div>
                    <div className="text-xl font-semibold mb-2 sticky top-0 bg-panel z-10 py-2">Cartella</div>
                    {selectedProject && <FilesTree projectId={selectedProject.id} />}
                  </div>
                  <div>
                    <div className="text-xl font-semibold mb-2 flex justify-between items-center sticky top-0 bg-panel z-10 py-2">
                      Chat
                      <button className="btn text-xs" onClick={startNewChat}>+ Nuova</button>
                    </div>
                    <ChatsSection />
                  </div>
                </div>
             </div>
          )}
        </aside>

        {/* --- DESTRA --- */}
        <section className="panel flex flex-col overflow-hidden h-full relative">
            
            {/* Header Destro */}
            <div className="flex-none p-4 flex items-center justify-between border-b border-white/10 bg-panel/50 backdrop-blur-sm z-20">
              <RagEngineSelector />
              <div className="flex items-center gap-2">
                
                {/* Tasto Metriche */}
                <button className={`iconbtn ${showMetrics ? 'bg-userchat text-white' : ''}`} onClick={openGlobalMetrics} title="Metriche">
                  📊
                </button>
                
                {/* Tasto Salva */}
                <button className="iconbtn" onClick={openSaveChat} title="Salva Chat">
                  💾
                </button>

                {/* --- NUOVO TASTO SETTINGS --- */}
                <button 
                  className={`iconbtn ${showSettings ? 'bg-userchat text-white' : ''}`} 
                  onClick={openSettings} 
                  title="Impostazioni"
                >
                  ⚙️
                </button>

              </div>
            </div>

            <div className="flex-1 overflow-hidden relative bg-bg/30">
              {view === 'file' ? <FileViewer /> : <ChatView />}
            </div>

        </section>
      </div>

      <NewProjectModal />
      <SaveChatModal />
    </div>
  )
}