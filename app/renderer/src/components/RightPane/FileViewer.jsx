import React, { useEffect, useState } from 'react'
import { useAppStore } from '../../store/useAppStore.js'
import { api } from '../../lib/api.js'
import UIIcon from '../UIIcon.jsx'

export default function FileViewer(){
  const { openedFile, closeFile } = useAppStore()
  const [content, setContent] = useState('')
  const [b64, setB64] = useState(null) // {mime, data}

  useEffect(()=>{
    async function load(){
      if(!openedFile) return
      setContent(''); setB64(null)
      // prova testo
      const txt = await api.getFile(openedFile)
      if (txt && !txt.startsWith('[')) { // grezzo: se non è messaggio di placeholder
        setContent(txt)
      } else {
        // prova base64 (img/pdf)
        try {
          const res = await api.getFileB64(openedFile)
          setB64(res)
        } catch {
          // fallback: niente anteprima
          setContent(txt) // il messaggio placeholder
        }
      }
    }
    load()
  }, [openedFile])

  if(!openedFile) return null
  const filename = openedFile.split('/').pop()

  return (
    <div className="file-viewer">
      <div className="file-viewer-header">
        <div className="file-name-chip"><UIIcon name="document" size={14} /><span>{filename}</span></div>
        <button className="secondary-btn" onClick={()=>window.electronAPI?.openPath(openedFile)}><UIIcon name="external" size={13} />Apri con…</button>
        <button className="ml-auto iconbtn" onClick={closeFile} aria-label="Chiudi anteprima"><UIIcon name="close" size={15} /></button>
      </div>

      <div className="file-preview custom-scrollbar">

        {b64 ? (
          b64.mime === 'application/pdf' ? (
            <iframe
              title="pdf"
              className="h-full w-full rounded-lg border-0"
              src={`data:${b64.mime};base64,${b64.data}`}
            />
          ) : (
            <img
              alt={filename}
              className="h-auto max-w-full rounded-lg"
              src={`data:${b64.mime};base64,${b64.data}`}
            />
          )
        ) : (
          <pre>
            {content || 'Anteprima non disponibile per questo file.'}
          </pre>
        )}
      </div>
    </div>
  )
}
