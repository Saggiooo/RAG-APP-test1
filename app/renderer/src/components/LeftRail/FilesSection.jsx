import React, { useEffect, useState } from 'react'
import { api } from '../../lib/api.js'
import { useAppStore } from '../../store/useAppStore.js'

// Importiamo le icone da Bootstrap Icons (bs)
import { 
  BsFileEarmarkPdfFill, 
  BsFileEarmarkWordFill, 
  BsFileEarmarkExcelFill, 
  BsFileEarmarkPptFill, 
  BsFileEarmarkImageFill, 
  BsFileEarmarkCodeFill, 
  BsFileEarmarkTextFill,
  BsFileEarmarkZipFill,
  BsFiletypeHtml,
  BsFiletypeMd,
  BsFiletypeYml,
  BsFiletypeJson,
  BsFiletypeSql,
  BsDatabaseFill
} from "react-icons/bs";

// Helper per scegliere l'icona
const getFileIcon = (filename) => {
  const ext = filename.split('.').pop().toLowerCase();
  const style = "w-4 h-4 flex-shrink-0"; // Dimensione fissa per allineamento

  switch(ext) {
    // DOCUMENTI UFFICIO
    case 'pdf': 
      return <BsFileEarmarkPdfFill className={`${style} text-red-500`} />;
    case 'doc': 
    case 'docx': 
      return <BsFileEarmarkWordFill className={`${style} text-blue-500`} />;
    case 'xls':
    case 'xlsx':
    case 'csv': 
      return <BsFileEarmarkExcelFill className={`${style} text-green-500`} />;
    case 'ppt':
    case 'pptx': 
      return <BsFileEarmarkPptFill className={`${style} text-orange-500`} />;
    
    // DOCUMENTAZIONE & TESTO
    case 'md': 
    case 'markdown':
      return <BsFiletypeMd className={`${style} text-gray-300`} />;
    case 'txt': 
      return <BsFileEarmarkTextFill className={`${style} text-gray-400`} />;

    // IMMAGINI
    case 'png':
    case 'jpg':
    case 'jpeg': 
    case 'webp':
    case 'gif':
    case 'svg':
      return <BsFileEarmarkImageFill className={`${style} text-purple-400`} />;

    // WEB & DATI
    case 'html': 
    case 'htm':
      return <BsFiletypeHtml className={`${style} text-orange-600`} />;
    case 'json': 
      return <BsFiletypeJson className={`${style} text-yellow-400`} />;
    case 'xml':
    case 'yaml':
    case 'yml':
      return <BsFiletypeYml className={`${style} text-indigo-400`} />;
    case 'sql':
    case 'db':
    case 'sqlite':
      return <BsDatabaseFill className={`${style} text-cyan-500`} />;

    // CODICE
    case 'js':
    case 'jsx':
    case 'ts':
    case 'tsx':
    case 'py':
    case 'java':
    case 'c':
    case 'cpp':
      return <BsFileEarmarkCodeFill className={`${style} text-yellow-500`} />;

    // ARCHIVI
    case 'zip':
    case 'rar':
    case '7z':
    case 'tar':
    case 'gz':
      return <BsFileEarmarkZipFill className={`${style} text-gray-500`} />;

    // DEFAULT
    default: 
      return <BsFileEarmarkTextFill className={`${style} text-gray-600 opacity-50`} />;
  }
}

export default function FilesSection({ projectId }) {
  const [files, setFiles] = useState([])
  const { openFile } = useAppStore()

  // Ricarica i file quando cambia il progetto
  useEffect(() => { 
    if (projectId) {
        api.listFiles(projectId).then(setFiles) 
    }
  }, [projectId])

  const handleDelete = (e, file) => {
      e.stopPropagation();
      if(confirm(`Vuoi rimuovere ${file} dalla lista?`)) {
          alert('Logica delete da implementare nel backend!')
      }
  }

  return (
    <div className="flex flex-col h-full">
      {/* LISTA FILE SCROLLABILE */}
      <ul className="flex-1 overflow-y-auto custom-scrollbar p-2 space-y-1">
        {files.map((f) => {
          const fileName = f.split('/').pop()
          
          return (
            <li 
              key={f} 
              className="group flex items-center justify-between gap-2 p-2 rounded-lg hover:bg-white/5 transition-colors cursor-pointer border border-transparent hover:border-white/5"
              onClick={() => openFile(f)}
              title={fileName}
            >
              {/* Parte Sinistra: Icona + Nome */}
              <div className="flex items-center gap-3 min-w-0 overflow-hidden">
                {getFileIcon(fileName)}
                <span className="truncate text-sm text-text opacity-80 group-hover:opacity-100 transition-opacity">
                  {fileName}
                </span>
              </div>

              {/* Parte Destra: Azioni (Visibili solo on hover) */}
              <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                {/* Apri nel sistema */}
                <button 
                  className="p-1.5 rounded hover:bg-white/10 text-muted hover:text-blue-400 transition-colors" 
                  title="Apri nel sistema operativo"
                  onClick={(e) => { e.stopPropagation(); window.electronAPI.openPath(f) }}
                >
                  <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14"></path></svg>
                </button>
                
                {/* Elimina */}
                <button 
                  className="p-1.5 rounded hover:bg-white/10 text-muted hover:text-red-400 transition-colors" 
                  title="Elimina file"
                  onClick={(e) => handleDelete(e, fileName)}
                >
                  <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"></path></svg>
                </button>
              </div>
            </li>
          )
        })}
        
        {files.length === 0 && (
          <div className="text-center text-xs text-muted py-8 flex flex-col items-center gap-2">
            <span className="text-2xl opacity-20">📂</span>
            <span>Nessun file nel progetto</span>
          </div>
        )}
      </ul>
      
      {/* FOOTER: Tasto Aggiungi */}
      <div className="mt-2 p-2 border-t border-white/5">
        <button 
          className="btn w-full flex justify-center items-center gap-2 text-text bg-soft hover:bg-white/10" 
          onClick={() => alert('TODO: Apri dialog selezione file')}
        >
          <span className="text-lg leading-none">+</span> 
          <span className="text-sm font-medium">Aggiungi Documenti</span>
        </button>
      </div>
    </div>
  )
}