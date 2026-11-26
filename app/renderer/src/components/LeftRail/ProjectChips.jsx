import React from 'react'
import { useAppStore } from '../../store/useAppStore.js'
import UIIcon from '../UIIcon.jsx'

export default function ProjectChips(){
  const { projects, selectedProject, selectProject } = useAppStore()

  return (
    <div className="project-list">
      {projects.length === 0 && <div className="compact-empty">Nessun workspace disponibile.</div>}
      {projects.map((p)=> {
        const active = selectedProject?.id===p.id
        return (
          <button
            key={p.id}
            onClick={()=>selectProject(p)}
            className={`project-item ${active ? 'is-active' : ''}`}
          >
            <span className="project-glyph"><UIIcon name="folder" size={13} /></span>
            <span className="project-name">{p.name}</span>
            {active && <span className="ml-auto status-dot" />}
          </button>
        )
      })}
    </div>
  )
}
