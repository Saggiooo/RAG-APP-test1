import React, { useEffect, useRef, useState } from 'react'
import { api } from '../../lib/api.js'
import { useAppStore } from '../../store/useAppStore.js'
import UIIcon from '../UIIcon.jsx'

// Helper Icone
const getNodeIcon = (node, isOpen) => {
  if (node.type === 'dir') {
    return <UIIcon name={isOpen ? 'folderOpen' : 'folder'} size={14} className="tree-folder-icon flex-shrink-0" />
  }
  const ext = node.name.split('.').pop().toLowerCase()
  if (['png', 'jpg', 'jpeg', 'svg', 'webp'].includes(ext)) return <UIIcon name="image" size={14} className="tree-file-icon flex-shrink-0" />
  if (['js', 'jsx', 'ts', 'tsx', 'py', 'java', 'cpp', 'html', 'json', 'yaml', 'yml'].includes(ext)) return <UIIcon name="fileCode" size={14} className="tree-file-icon flex-shrink-0" />
  if (['sql', 'db', 'sqlite'].includes(ext)) return <UIIcon name="database" size={14} className="tree-file-icon flex-shrink-0" />
  return <UIIcon name="document" size={14} className="tree-file-icon flex-shrink-0" />
}

export default function FilesTree({ projectId }) {
  const { openFile, ragPipeline, setIsIndexing, setToast } = useAppStore()
  const [tree, setTree] = useState(null)
  const [expanded, setExpanded] = useState({}) 
  const [refreshKey, setRefreshKey] = useState(0)
  const treeFingerprint = useRef(null)
  const syncRunning = useRef(false)

  const fingerprint = (node) => {
    if (!node) return ''
    const own = `${node.type}:${node.path}:${node.size ?? ''}:${node.mtime_ns ?? ''}`
    return [own, ...(node.children || []).map(fingerprint)].join('|')
  }

  const syncLocalIndex = async ({ notify = false } = {}) => {
    if (!projectId || !ragPipeline || syncRunning.current) return
    syncRunning.current = true
    setIsIndexing(true, 'tutti')
    try {
      const result = await api.ragEnsureIndex(ragPipeline, projectId, true)
      if (notify || result.reindexed) {
        setToast({
          type: 'success',
          title: result.reindexed
            ? `Tutti gli artifact aggiornati (${result.status?.processed || 0} file)`
            : 'Tutti gli artifact sono già aggiornati',
          metrics: result.status?.benchmark || null,
        })
      }
    } catch (error) {
      console.error('[FilesTree] sincronizzazione indice fallita', error)
      setToast({ type: 'error', title: 'Aggiornamento indice fallito', metrics: null })
    } finally {
      syncRunning.current = false
      setIsIndexing(false)
    }
  }

  useEffect(() => {
    let alive = true
    const fetchTree = async () => {
      try {
        if(!projectId) return
        const t = await api.getTree(projectId)
        if (alive) {
          setTree(t)
          const nextFingerprint = fingerprint(t)
          const corpusChanged = treeFingerprint.current !== null
            && treeFingerprint.current !== nextFingerprint
          treeFingerprint.current = nextFingerprint
          // Apri automaticamente solo la cartella radice all'avvio
          if (t && Object.keys(expanded).length === 0) {
            setExpanded({ [t.path]: true })
          }
          if (corpusChanged) await syncLocalIndex()
        }
      } catch (e) { console.error(e) }
    }
    fetchTree()
    // Polling ogni 5s
    const id = setInterval(fetchTree, 5000)
    return () => { alive = false; clearInterval(id) }
  }, [projectId, refreshKey, ragPipeline])

  const handleRefresh = async () => {
    setRefreshKey(key => key + 1)
    await syncLocalIndex({ notify: true })
  }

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
          className={`tree-row group ${isOpen && isDir ? 'is-open' : ''}`}
          style={{ paddingLeft: `${paddingLeft}px` }}
          onClick={() => handleOpen(node)}
        >
          <div className="tree-node-main">
            <span 
              className={`tree-chevron ${isDir ? 'opacity-100' : 'opacity-0'}`}
              onClick={(e) => isDir && toggle(e, node.path)}
            >
              {isDir && <UIIcon name={isOpen ? 'chevronDown' : 'chevronRight'} size={10} />}
            </span>
            {getNodeIcon(node, isOpen)}
            <span className={`tree-node-name ${isDir ? 'is-folder' : ''}`}>
              {node.name}
            </span>
          </div>

          <div className="tree-actions">
            <button className="tree-action" onClick={(e) => { e.stopPropagation(); window.electronAPI?.openPath(node.path) }} title="Apri nel sistema" aria-label="Apri nel sistema">
              <UIIcon name="external" size={12} />
            </button>
            <button className="tree-action is-danger" onClick={(e) => handleDelete(e, node)} title="Elimina" aria-label="Elimina">
              <UIIcon name="trash" size={12} />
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
    <div>
      <div className="path-strip" title={tree.display_path || tree.path}>
        <UIIcon name="folderOpen" size={12} />
        <span>{tree.display_path || tree.path}</span>
      </div>

      <div className="tree-frame">
        <div className="tree-toolbar">
            <span className="tree-caption">Indice locale</span>
            <button onClick={handleRefresh} className="quiet-icon-btn" title="Rileggi la cartella e aggiorna l'indice" aria-label="Aggiorna indice locale">
              <UIIcon name="refresh" size={12} />
            </button>
        </div>

        <div className="tree-scroll custom-scrollbar">
           <NodeRow node={tree} depth={0} />
        </div>
      </div>

      <button 
        className="secondary-btn add-file-btn"
        onClick={() => alert('TODO: Upload')}
      >
        <UIIcon name="upload" size={13} /> Aggiungi file
      </button>
    </div>
  )
}
