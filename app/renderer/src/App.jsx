import React, { useEffect } from 'react'
import { useAppStore } from './store/useAppStore.js'
import { api } from './lib/api.js'

import RagEngineSelector from './components/Header/RagEngineSelector.jsx'
import ProjectChips from './components/LeftRail/ProjectChips.jsx'
import FilesTree from './components/LeftRail/FilesTree.jsx'
import ChatsSection from './components/LeftRail/ChatsSection.jsx'
import MetricsPanel from './components/LeftRail/MetricsPanel.jsx'
import SettingsPanel from './components/LeftRail/SettingsPanel.jsx'
import ChatView from './components/RightPane/ChatView.jsx'
import FileViewer from './components/RightPane/FileViewer.jsx'
import NewProjectModal from './components/Modals/NewProjectModal.jsx'
import SaveChatModal from './components/Modals/SaveChatModal.jsx'
import IndexingProgressBar from './components/IndexingProgressBar'
import ToastNotification from './components/ToastNotification'
import UIIcon, { BrandMark } from './components/UIIcon.jsx'

export default function App() {
  const {
    setProjects,
    selectedProject,
    selectProject,
    view,
    openSaveChat,
    startNewChat,
    showMetrics,
    openGlobalMetrics,
    openNewProject,
    showSettings,
    openSettings,
    initializeOpenAIKey,
    chats,
    currentChatId,
    deleteCurrentChat,
    isDeletingChat,
  } = useAppStore()

  const deleteOpenChat = () => {
    const activeChat = chats.find((chat) => chat.id === currentChatId)
    const chatName = activeChat?.title ? ` “${activeChat.title}”` : ''
    if (!window.confirm(`Eliminare definitivamente la conversazione${chatName}?`)) return
    void deleteCurrentChat()
  }

  useEffect(() => {
    void initializeOpenAIKey()
  }, [initializeOpenAIKey])

  useEffect(() => {
    void (async () => {
      const data = await api.listProjects()
      setProjects(data)
      if (data.length && !useAppStore.getState().selectedProject) selectProject(data[0])
    })()
  }, [selectProject, setProjects])

  return (
    <div className="app-shell h-screen w-screen overflow-hidden text-text">
      <IndexingProgressBar />
      <ToastNotification />

      <div className="workspace-grid h-full min-h-0">
        <aside className="sidebar-shell min-h-0 overflow-hidden">
          {showSettings ? (
            <SettingsPanel />
          ) : showMetrics ? (
            <MetricsPanel />
          ) : (
            <div className="flex h-full min-h-0 flex-col">
              <header className="brand-header">
                <div className="flex items-center gap-3">
                  <div className="brand-mark-wrap">
                    <BrandMark className="h-8 w-8" />
                  </div>
                  <div className="min-w-0">
                    <h1 className="brand-title">RAG Studio</h1>
                    <p className="brand-kicker">Di Simone Saggese</p>
                  </div>
                </div>
              </header>

              <div className="sidebar-section project-section">
                <div className="section-heading-row">
                  <span className="section-eyebrow">Workspace</span>
                  <button className="quiet-icon-btn" onClick={openNewProject} title="Nuovo progetto" aria-label="Nuovo progetto">
                    <UIIcon name="plus" size={15} />
                  </button>
                </div>
                <ProjectChips />
              </div>

              <div className="sidebar-scroll custom-scrollbar">
                <section className="sidebar-section">
                  <div className="section-heading-row">
                    <div className="flex items-center gap-2">
                      <UIIcon name="folder" size={15} />
                      <h2 className="section-title">Documenti</h2>
                    </div>
                  </div>
                  {selectedProject ? <FilesTree projectId={selectedProject.id} /> : <div className="compact-empty">Crea un progetto per aggiungere documenti.</div>}
                </section>

                <section className="sidebar-section chat-section">
                  <div className="section-heading-row">
                    <div className="flex items-center gap-2">
                      <UIIcon name="archive" size={15} />
                      <h2 className="section-title">Conversazioni</h2>
                    </div>
                    <button className="quiet-icon-btn" onClick={startNewChat} title="Nuova chat" aria-label="Nuova chat">
                      <UIIcon name="plus" size={15} />
                    </button>
                  </div>
                  <ChatsSection />
                </section>
              </div>
            </div>
          )}
        </aside>

        <main className="content-shell min-h-0 overflow-hidden">
          <header className="command-bar">
            <RagEngineSelector />
            <div className="command-actions">
              <button className={`command-icon-btn ${showMetrics ? 'is-active' : ''}`} onClick={openGlobalMetrics} title="Metriche sessione" aria-label="Metriche sessione">
                <UIIcon name="chart" />
              </button>
              <button className="command-icon-btn" onClick={openSaveChat} title="Salva chat" aria-label="Salva chat">
                <UIIcon name="save" />
              </button>
              <button className={`command-icon-btn ${showSettings ? 'is-active' : ''}`} onClick={openSettings} title="Impostazioni" aria-label="Impostazioni">
                <UIIcon name="key" />
              </button>
              {currentChatId && view === 'chat' && (
                <button
                  type="button"
                  className="command-icon-btn is-danger"
                  onClick={deleteOpenChat}
                  disabled={isDeletingChat}
                  title="Elimina conversazione"
                  aria-label="Elimina conversazione aperta"
                >
                  <UIIcon name="trash" />
                </button>
              )}
            </div>
          </header>

          <div className="content-stage">
            {view === 'file' ? <FileViewer /> : <ChatView />}
          </div>
        </main>
      </div>

      <NewProjectModal />
      <SaveChatModal />
    </div>
  )
}
