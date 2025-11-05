import React, { useState } from 'react'
import { useAppStore } from '../../store/useAppStore.js'

export default function NewProjectModal(){
  const { newProjectOpen, closeNewProject, projects, setProjects, selectProject } = useAppStore()
  const [name, setName] = useState('')
  const [folder, setFolder] = useState('')
  const [busy, setBusy] = useState(false)

  if(!newProjectOpen) return null

  async function browse(){
    try {
      if (!window.electronAPI || !window.electronAPI.chooseFolder) {
        alert('API non disponibile: preload non caricato. Controlla app/electron/preload.js e webPreferences.')
        return
      }
      const chosen = await window.electronAPI.chooseFolder()
      if (chosen) setFolder(chosen)
    } catch (e) {
      console.error('chooseFolder error', e)
      alert('Errore durante la selezione della cartella.')
    }
  }

  async function createProject(){
    if(!name.trim() || !folder.trim()){
      alert('Inserisci un nome e scegli una cartella.')
      return
    }
    try {
      setBusy(true)
      if (!window.electronAPI || !window.electronAPI.getBackendBaseUrl) {
        alert('API non disponibile: preload non caricato. Controlla app/electron/preload.js e webPreferences.')
        return
      }
      const baseUrl = await window.electronAPI.getBackendBaseUrl()
      const res = await fetch(`${baseUrl}/projects`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: name.trim(), folder_path: folder.trim() })
      })

      if(!res.ok){
        const err = await res.json().catch(()=>({detail:'Errore inatteso'}))
        alert(`Errore creazione progetto: ${err.detail || res.statusText}`)
        return
      }

      const newProj = await res.json()
      setProjects([...projects, newProj])
      selectProject(newProj)
      setName('')
      setFolder('')
      closeNewProject()
    } catch (e) {
      console.error('createProject error', e)
      alert('Errore durante la creazione del progetto.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      {/* backdrop */}
      <div className="absolute inset-0 bg-black/60" onClick={closeNewProject} />
      {/* dialog */}
      <div className="relative z-10 panel w-[520px] max-w-[95vw] p-5">
        <div className="text-xl font-semibold mb-4">Nuovo progetto</div>

        <div className="space-y-4">
          <div>
            <label className="block text-sm mb-1">Nome progetto</label>
            <input
              value={name}
              onChange={(e)=>setName(e.target.value)}
              className="w-full px-3 py-2 rounded-lg bg-soft outline-none"
              placeholder="Es. Documentazione Cliente ACME"
            />
          </div>

          <div>
            <label className="block text-sm mb-1">Cartella da osservare</label>
            <div className="flex gap-2">
              <input
                value={folder}
                onChange={(e)=>setFolder(e.target.value)}
                className="flex-1 px-3 py-2 rounded-lg bg-soft outline-none"
                placeholder="/percorso/alla/cartella"
              />
              <button className="btn" onClick={browse}>Sfoglia…</button>
            </div>
            <p className="text-muted text-xs mt-1">
              I file in questa cartella verranno indicizzati per il RAG.
            </p>
          </div>
        </div>

        <div className="mt-6 flex justify-end gap-2">
          <button className="btn" onClick={closeNewProject} disabled={busy}>Annulla</button>
          <button className="btn" onClick={createProject} disabled={busy}>{busy ? 'Creo…' : 'Crea'}</button>
        </div>
      </div>
    </div>
  )
}
