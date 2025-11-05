import React, { useEffect, useState } from 'react'
import { api } from '../../lib/api.js'
import { useAppStore } from '../../store/useAppStore.js'

const icon = (ext)=> ({
  pdf:'📕', docx:'📘', doc:'📘', jpeg:'🖼️', jpg:'🖼️', png:'🖼️', csv:'📄', txt:'📄'
}[ext]||'📄')

export default function FilesSection({ projectId }){
  const [files, setFiles] = useState([])
  const { openFile } = useAppStore()

  useEffect(()=>{ api.listFiles(projectId).then(setFiles) },[projectId])

  return (
    <div className="panel p-3">
      <ul className="space-y-2 max-h-64 overflow-auto pr-1">
        {files.map((f)=>{
          const ext = f.split('.').pop().toLowerCase()
          return (
            <li key={f} className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-3 min-w-0">
                <span>{icon(ext)}</span>
                <span className="truncate">{f.split('/').pop()}</span>
              </div>
              <div className="flex items-center gap-2">
                <button className="btn" onClick={()=>openFile(f)}>Apri</button>
                <button className="btn" onClick={()=>window.electronAPI.openPath(f)}>Apri con…</button>
                <button className="btn" onClick={()=>alert('TODO: delete')}>Elimina</button>
              </div>
            </li>
          )
        })}
      </ul>
      <div className="mt-3">
        <button className="btn" onClick={()=>alert('TODO: upload/add')}>+ Aggiungi file…</button>
      </div>
    </div>
  )
}
