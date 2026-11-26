import React, { useState, useRef } from 'react'
import { useAppStore } from '../../store/useAppStore.js'
import { api } from '../../lib/api.js'
import UIIcon from '../UIIcon.jsx'

export default function NewProjectModal(){
  const { newProjectOpen, closeNewProject, projects, setProjects, selectProject } = useAppStore()
  const [name, setName] = useState('')
  const [folder, setFolder] = useState('')
  const [busy, setBusy] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [uploadInfo, setUploadInfo] = useState(null)   // "12 file caricati"
  const [suggestions, setSuggestions] = useState(null) // cartelle già presenti sul server
  const fileInputRef = useRef(null)

  if(!newProjectOpen) return null

  const isElectron = !!window.electronAPI?.chooseFolder

  // ---- Upload dei file scelti dal Finder verso DOCUMENTS_ROOT ----
  async function uploadPickedFiles(folderName, files){
    if (!files.length) {
      alert('La cartella selezionata non contiene file (le sottocartelle vengono ignorate).')
      return
    }
    setUploading(true)
    setUploadInfo(null)
    try {
      const res = await api.uploadFolder(folderName, files)
      setFolder(res.folder_path)
      if (!name.trim()) setName(folderName)
      setUploadInfo(`${res.saved} file caricati in ${res.folder_path}`)
    } catch (e) {
      console.error('uploadFolder error', e)
      alert(`Errore upload: ${e.response?.data?.detail || e.message}`)
    } finally {
      setUploading(false)
    }
  }

  async function browse(){
    // 1) App Electron: dialog nativo con path reale del filesystem
    if (isElectron) {
      try {
        const chosen = await window.electronAPI.chooseFolder()
        if (chosen) setFolder(chosen)
      } catch (e) {
        console.error('chooseFolder error', e)
        alert('Errore durante la selezione della cartella.')
      }
      return
    }

    // 2) Browser moderno (Chrome/Edge): Finder via File System Access API,
    //    poi upload dei file top-level nel volume documenti
    if (window.showDirectoryPicker) {
      try {
        const dirHandle = await window.showDirectoryPicker()
        const files = []
        for await (const entry of dirHandle.values()) {
          if (entry.kind === 'file' && !entry.name.startsWith('.')) {
            files.push(await entry.getFile())
          }
        }
        await uploadPickedFiles(dirHandle.name, files)
      } catch (e) {
        if (e?.name !== 'AbortError') { // AbortError = utente ha annullato il Finder
          console.error('showDirectoryPicker error', e)
          alert(`Errore selezione cartella: ${e.message}`)
        }
      }
      return
    }

    // 3) Fallback (Safari/Firefox): input webkitdirectory — apre comunque il Finder
    fileInputRef.current?.click()
  }

  async function onFallbackPick(e){
    const all = [...(e.target.files || [])]
    e.target.value = '' // reset per permettere ri-selezione
    if (!all.length) return
    // webkitRelativePath = "NomeCartella/file.pdf" → teniamo solo i file top-level
    const folderName = all[0].webkitRelativePath.split('/')[0] || 'progetto'
    const topLevel = all.filter(f => {
      const parts = f.webkitRelativePath.split('/')
      return parts.length === 2 && !parts[1].startsWith('.')
    })
    await uploadPickedFiles(folderName, topLevel)
  }

  async function loadSuggestions(){
    try {
      const res = await api.browseDocuments()
      setSuggestions(res.available ? res.folders : [])
    } catch { setSuggestions([]) }
  }

  async function createProject(){
    if(!name.trim() || !folder.trim()){
      alert('Inserisci un nome e scegli una cartella.')
      return
    }
    try {
      setBusy(true)
      const newProj = await api.createProject({ name: name.trim(), folder_path: folder.trim() })
      setProjects([...projects, newProj])
      selectProject(newProj)
      setName(''); setFolder(''); setSuggestions(null); setUploadInfo(null)
      closeNewProject()
    } catch (e) {
      console.error('createProject error', e)
      alert(`Errore creazione progetto: ${e.response?.data?.detail || e.message}`)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="modal-backdrop" onMouseDown={closeNewProject}>
      <div className="modal-card" onMouseDown={(event) => event.stopPropagation()}>
        <h2 className="modal-title">Nuovo progetto</h2>
        <p className="modal-copy">Collega una cartella di documenti al tuo workspace locale.</p>

        <div className="space-y-4">
          <div>
            <label className="field-label">Nome progetto</label>
            <input
              value={name}
              onChange={(e)=>setName(e.target.value)}
              className="input"
              placeholder="Es. Documentazione Cliente ACME"
            />
          </div>

          <div>
            <label className="field-label">Cartella da osservare</label>
            <div className="flex gap-2">
              <input
                value={folder}
                onChange={(e)=>setFolder(e.target.value)}
                className="input flex-1"
                placeholder={isElectron ? '/percorso/alla/cartella' : 'Scegli con Sfoglia…'}
              />
              <button className="secondary-btn" onClick={browse} disabled={uploading}>
                <UIIcon name="folderOpen" size={13} />
                {uploading ? 'Carico…' : 'Sfoglia…'}
              </button>
            </div>

            {/* input nascosto per il fallback webkitdirectory */}
            <input
              ref={fileInputRef}
              type="file"
              webkitdirectory=""
              directory=""
              multiple
              className="hidden"
              onChange={onFallbackPick}
            />

            {uploadInfo && (
              <p className="mt-2 flex items-center gap-1 text-[10px] text-[#8fab86]"><UIIcon name="check" size={12} />{uploadInfo}</p>
            )}

            {/* Cartelle già caricate sul server (opzione secondaria, solo browser) */}
            {!isElectron && (
              <div className="mt-2">
                {suggestions === null ? (
                  <button className="text-[10px] text-muted underline underline-offset-4" onClick={loadSuggestions}>
                    …oppure scegli una cartella già caricata
                  </button>
                ) : suggestions.length > 0 ? (
                  <div className="flex flex-wrap gap-2">
                    {suggestions.map((f) => (
                      <button
                        key={f}
                        className={`meta-tag cursor-pointer ${
                          folder === f
                            ? 'border-[#4b8cff] text-[#8bb9ff]'
                            : ''
                        }`}
                        onClick={() => setFolder(f)}
                      >
                        <UIIcon name="folder" size={11} />{f.split('/').pop()}
                      </button>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-muted">Nessuna cartella già caricata.</p>
                )}
              </div>
            )}

            <p className="text-muted text-xs mt-1">
              {isElectron
                ? 'I file in questa cartella verranno indicizzati per il RAG.'
                : 'I file della cartella scelta vengono copiati nell\'area documenti dell\'app (data/documents). Modifiche fatte dopo alla cartella originale non si sincronizzano da sole.'}
            </p>
          </div>
        </div>

        <div className="modal-actions">
          <button className="secondary-btn" onClick={closeNewProject} disabled={busy || uploading}>Annulla</button>
          <button className="primary-btn" onClick={createProject} disabled={busy || uploading}><UIIcon name="plus" size={13} />{busy ? 'Creazione…' : 'Crea progetto'}</button>
        </div>
      </div>
    </div>
  )
}
