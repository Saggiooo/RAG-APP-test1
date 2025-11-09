import React from 'react'
import { useAppStore } from '../../store/useAppStore.js'

export default function ProjectChips(){
  const { projects, selectedProject, selectProject, openNewProject } = useAppStore()
  const colorClasses = ['bg-chipBlue','bg-chipAmber','bg-chipPurple']

  return (
    <div className="flex flex-wrap gap-2 pb-2 items-center py-3">
      <button
        onClick={openNewProject}
        className="badge bg-soft text-white hover:bg-white/10 whitespace-nowrap"
      >
        + Nuovo progetto
      </button>


      {projects.map((p,i)=> {
        const active = selectedProject?.id===p.id
        const color = colorClasses[i % colorClasses.length]
        return (
          <button
            key={p.id}
            onClick={()=>selectProject(p)}
            className={`badge ${color} ${active ? 'ring-2 ring-white/40' : ''}`}
          >
            <span className="inline-block w-4 h-4 rounded mr-1 bg-white/20"></span>
            {p.name}
          </button>
        )
      })}
    </div>
  )
}
