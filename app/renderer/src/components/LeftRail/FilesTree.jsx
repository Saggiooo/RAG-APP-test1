import React, { useEffect, useState, useMemo } from 'react'
import { api } from '../../lib/api.js'
import { useAppStore } from '../../store/useAppStore.js'

const iconFor = (node) => {
  if (node.type === 'dir') return '📁'
  const ext = node.name.split('.').pop().toLowerCase()
  if (['png','jpg','jpeg'].includes(ext)) return '🖼️'
  if (ext === 'pdf') return '📕'
  if (['txt','md','csv','json','py','js','ts','log','ini','yaml','yml','html','css'].includes(ext)) return '📄'
  return '📄'
}

export default function FilesTree({ projectId }){
  const { openFile, ragProvider, projects, selectedProject } = useAppStore()
  const [tree, setTree] = useState(null)
  const [expanded, setExpanded] = useState({})
  const [refreshKey, setRefreshKey] = useState(0)

  // polling leggero ogni 5s (puoi togliere e usare solo il bottone Aggiorna)
  useEffect(()=>{
    let alive = true
    const fetchTree = async ()=> {
      try {
        const t = await api.getTree(projectId)
        if (alive) setTree(t)
      } catch(e) { /* ignore */ }
    }
    fetchTree()
    const id = setInterval(fetchTree, 5000)
    return ()=> { alive=false; clearInterval(id) }
  }, [projectId, refreshKey])

  const toggle = (path) => setExpanded(s => ({...s, [path]: !s[path]}))
  const isExpanded = (path) => !!expanded[path]

  const handleOpen = async (node) => {
    const ext = node.name.split('.').pop().toLowerCase()
    if (['txt','md','csv','json','py','js','ts','log','ini','yaml','yml','html','css'].includes(ext)) {
      openFile(node.path) // FileViewer usa /file (testo)
    } else if (['png','jpg','jpeg','pdf'].includes(ext)) {
      openFile(node.path) // FileViewer gestirà via /file/b64
    } else {
      // fallback: apri con app di sistema
      window.electronAPI.openPath(node.path)
    }
  }

  const handleDelete = async (node) => {
    const isDir = node.type === 'dir'
    const msg = isDir
      ? `Eliminare la cartella "${node.name}"?\nPuoi confermare anche ricorsivamente.`
      : `Eliminare il file "${node.name}"?`
    if (!confirm(msg)) return
    const recursive = isDir ? confirm('Eliminazione ricorsiva? OK = sì, Annulla = no') : false
    await api.deletePath(node.path, recursive)
    // forza refresh
    setRefreshKey(k=>k+1)
  }

  const NodeRow = ({ node, depth=0 }) => {
    const pad = { paddingLeft: `${depth * 14}px` }
    return (
      <div>
        <div className="flex items-center justify-between py-1" style={pad}>
          <div className="flex items-center gap-2 min-w-0">
            {node.type === 'dir' ? (
              <button className="w-6 text-left" onClick={()=>toggle(node.path)}>
                {isExpanded(node.path) ? '▾' : '▸'}
              </button>
            ) : <span className="w-6" />}
            <span>{iconFor(node)}</span>
            <span className="truncate">{node.name}</span>
          </div>
          <div className="flex items-center gap-2">
            {node.type === 'file' && (
              <button className="btn" onClick={()=>handleOpen(node)}>Apri</button>
            )}
            {node.type === 'dir' && (
              <button className="btn" onClick={()=>toggle(node.path)}>
                {isExpanded(node.path) ? 'Chiudi' : 'Apri'}
              </button>
            )}
            <button className="btn" onClick={()=>window.electronAPI.openPath(node.path)}>Apri con…</button>
            <button className="btn" onClick={()=>handleDelete(node)}>Elimina</button>
          </div>
        </div>

        {node.type === 'dir' && isExpanded(node.path) && node.children?.length ? (
          <div>
            {node.children.map(child=>(
              <NodeRow key={child.path} node={child} depth={depth+1} />
            ))}
          </div>
        ) : null}
      </div>
    )
  }

  if (!tree) {
    return (
      <div className="panel p-3">
        <div className="text-sm text-muted">Caricamento albero…</div>
      </div>
    )
  }

  return (
    <div className="panel p-3">
      <div className="flex items-center justify-between mb-2">
        <div className="text-sm text-muted">Contenuto cartella</div>
        <button className="btn" onClick={()=>setRefreshKey(k=>k+1)}>Aggiorna</button>
      </div>
      <div className="max-h-64 overflow-auto pr-1">
        <NodeRow node={tree} depth={0} />
      </div>
      <div className="mt-3">
        <button className="btn" onClick={()=>alert('TODO: upload/add')}>+ Aggiungi file…</button>
      </div>
    </div>
  )
}
