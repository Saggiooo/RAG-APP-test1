import React, { useEffect, useState } from 'react'
import { useAppStore } from '../../store/useAppStore.js'
import { api } from '../../lib/api.js'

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
    <div className="h-full flex flex-col">
      <div className="flex items-center gap-3 mb-3">
        <span className="badge">{filename}</span>
        <button className="btn" onClick={()=>window.electronAPI.openPath(openedFile)}>Apri con…</button>
        <button className="ml-auto iconbtn" onClick={closeFile}>✕</button>
      </div>

      <div className="flex-1 overflow-auto panel p-4 flex items-center justify-center">

        {b64 ? (
          b64.mime === 'application/pdf' ? (
            <iframe
              title="pdf"
              className="w-full h-full"
              src={`data:${b64.mime};base64,${b64.data}`}
            />
          ) : (
            <img
              alt={filename}
              className="max-w-full h-auto"
              src={`data:${b64.mime};base64,${b64.data}`}
            />
          )
        ) : (
          <pre className="whitespace-pre-wrap leading-relaxed text-sm">
            {content || 'Anteprima non disponibile per questo file.'}
          </pre>
        )}
      </div>
    </div>
  )
}
