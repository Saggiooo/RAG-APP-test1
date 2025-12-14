import React, { useEffect, useState } from 'react'
import { api } from '../../lib/api.js'
import { useAppStore } from '../../store/useAppStore.js'

// Icone
import { 
  BsFileEarmarkPdfFill, BsFileEarmarkWordFill, BsFileEarmarkExcelFill, 
  BsFileEarmarkPptFill, BsFileEarmarkImageFill, BsFileEarmarkCodeFill, 
  BsFileEarmarkTextFill, BsFileEarmarkZipFill, BsFiletypeHtml, 
  BsFiletypeMd, BsFiletypeYml, BsFiletypeJson, BsDatabaseFill, 
  BsFolderFill, BsFolder2Open
} from "react-icons/bs";
import { FaChevronRight, FaChevronDown } from "react-icons/fa";

// Helper Icone
const getNodeIcon = (node, isOpen) => {
  if (node.type === 'dir') {
    return isOpen 
      ? <BsFolder2Open className="w-4 h-4 text-yellow-500 flex-shrink-0" />
      : <BsFolderFill className="w-4 h-4 text-yellow-500 flex-shrink-0" />
  }
  const ext = node.name.split('.').pop().toLowerCase();
  const style = "w-4 h-4 flex-shrink-0"; 
  switch(ext) {
    case 'pdf': return <BsFileEarmarkPdfFill className={`${style} text-red-500`} />;
    case 'doc': case 'docx': return <BsFileEarmarkWordFill className={`${style} text-blue-500`} />;
    case 'xls': case 'xlsx': case 'csv': return <BsFileEarmarkExcelFill className={`${style} text-green-500`} />;
    case 'ppt': case 'pptx': return <BsFileEarmarkPptFill className={`${style} text-orange-500`} />;
    case 'md': case 'markdown': return <BsFiletypeMd className={`${style} text-gray-300`} />;
    case 'txt': case 'log': return <BsFileEarmarkTextFill className={`${style} text-gray-400`} />;
    case 'png': case 'jpg': case 'jpeg': case 'svg': return <BsFileEarmarkImageFill className={`${style} text-purple-400`} />;
    case 'html': return <BsFiletypeHtml className={`${style} text-orange-600`} />;
    case 'json': return <BsFiletypeJson className={`${style} text-yellow-400`} />;
    case 'xml': case 'yaml': case 'yml': return <BsFiletypeYml className={`${style} text-indigo-400`} />;
    case 'sql': case 'db': return <BsDatabaseFill className={`${style} text-cyan-500`} />;
    case 'js': case 'ts': case 'py': case 'java': case 'cpp': return <BsFileEarmarkCodeFill className={`${style} text-yellow-500`} />;
    case 'zip': case 'rar': case '7z': return <BsFileEarmarkZipFill className={`${style} text-gray-500`} />;
    default: return <BsFileEarmarkTextFill className={`${style} text-gray-600 opacity-50`} />;
  }
}

export default function FilesTree({ projectId }) {
  const { openFile } = useAppStore()
  const [tree, setTree] = useState(null)
  const [expanded, setExpanded] = useState({}) 
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    let alive = true
    const fetchTree = async () => {
      try {
        if(!projectId) return
        const t = await api.getTree(projectId)
        if (alive) {
          setTree(t)
          // Apri automaticamente solo la cartella radice all'avvio
          if (t && Object.keys(expanded).length === 0) {
            setExpanded({ [t.path]: true })
          }
        }
      } catch (e) { console.error(e) }
    }
    fetchTree()
    // Polling ogni 5s
    const id = setInterval(fetchTree, 5000)
    return () => { alive = false; clearInterval(id) }
  }, [projectId, refreshKey])

  const toggle = (e, path) => {
    e.stopPropagation()
    setExpanded(s => ({ ...s, [path]: !s[path] }))
  }

  const handleOpen = (node) => {
    if (node.type === 'dir') {
      setExpanded(s => ({ ...s, [node.path]: !s[node.path] }))
    } else {
      openFile(node.path)
    }
  }

  const handleDelete = async (e, node) => {
    e.stopPropagation()
    const msg = node.type === 'dir' 
      ? `Eliminare cartella "${node.name}" e tutto il contenuto?` 
      : `Eliminare file "${node.name}"?`
    if (!confirm(msg)) return
    await api.deletePath(node.path, true) 
    setRefreshKey(k => k + 1)
  }

  const NodeRow = ({ node, depth = 0 }) => {
    const isDir = node.type === 'dir'
    const isOpen = expanded[node.path]
    // Padding incrementale per l'effetto albero
    const paddingLeft = depth * 14 + 8 

    return (
      <div className="select-none">
        <div 
          className={`
            group flex items-center justify-between py-1 pr-2 
            hover:bg-white/5 cursor-pointer transition-colors border-l-2 border-transparent
            ${isOpen && isDir ? 'border-l-blue-500/50 bg-white/[0.02]' : ''}
          `}
          style={{ paddingLeft: `${paddingLeft}px` }}
          onClick={() => handleOpen(node)}
        >
          {/* SX: Freccia + Icona + Nome */}
          <div className="flex items-center gap-2 min-w-0 overflow-hidden">
            <span 
              className={`text-gray-500 hover:text-white transition-colors w-4 flex justify-center cursor-pointer ${isDir ? 'opacity-100' : 'opacity-0'}`}
              onClick={(e) => isDir && toggle(e, node.path)}
            >
              {isDir && (isOpen ? <FaChevronDown size={10} /> : <FaChevronRight size={10} />)}
            </span>
            {getNodeIcon(node, isOpen)}
            <span className={`truncate text-sm ${isDir ? 'font-medium text-text' : 'text-gray-300'}`}>
              {node.name}
            </span>
          </div>

          {/* DX: Azioni Hover */}
          <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
            <button className="icon-action" onClick={(e) => { e.stopPropagation(); window.electronAPI.openPath(node.path) }} title="Apri cartella locale">
              ↗️
            </button>
            <button className="icon-action text-red-400 hover:text-red-300" onClick={(e) => handleDelete(e, node)} title="Elimina">
              elimina
            </button>
          </div>
        </div>

        {/* Ricorsione Figli */}
        {isDir && isOpen && node.children && (
          <div>
            {node.children.map(child => (
              <NodeRow key={child.path} node={child} depth={depth + 1} />
            ))}
          </div>
        )}
      </div>
    )
  }

  if (!tree) return <div className="text-xs text-muted p-2">Caricamento...</div>

  return (
    <div className="flex flex-col gap-2">
      
      {/* 1. PATH HEADER: Mostra il percorso completo */}
      <div className="px-2 py-1 text-[10px] text-muted font-mono truncate bg-black/20 rounded border border-white/5" title={tree.path}>
        📂 {tree.path}
      </div>

      {/* 2. AREA ALBERO CONTENUTA (Box Scrollabile) */}
      {/* max-h-[350px] forza lo scroll interno se la lista è lunga */}
      <div className="border border-white/5 rounded-lg bg-black/10 overflow-hidden flex flex-col">
        
        {/* Headerino interno */}
        <div className="flex items-center justify-between px-3 py-2 bg-white/5 border-b border-white/5">
            <span className="text-xs font-bold text-muted uppercase tracking-wider">Struttura</span>
            <button onClick={() => setRefreshKey(k => k + 1)} className="text-xs text-muted hover:text-white" title="Ricarica">↺</button>
        </div>

        {/* Scroll Area */}
        <div className="max-h-[300px] overflow-y-auto custom-scrollbar py-1">
           {/* Renderizziamo la ROOT (tree) invece dei children, così vedi la cartella madre */}
           <NodeRow node={tree} depth={0} />
        </div>

      </div>

      {/* 3. Footer Azioni */}
      <button 
        className="btn w-full flex justify-center items-center gap-2 text-text bg-soft hover:bg-white/10 mt-1" 
        onClick={() => alert('TODO: Upload')}
      >
        <span>+</span> Aggiungi File
      </button>

      {/* CSS locale per i bottoni azione */}
      <style>{`
        .icon-action { padding: 2px 6px; border-radius: 4px; font-size: 10px; color: #9ca3af; }
        .icon-action:hover { background: rgba(255,255,255,0.1); color: white; }
      `}</style>
    </div>
  )
}