import React, { useEffect, useState } from 'react'
import { api } from '../../lib/api.js'
import { useAppStore } from '../../store/useAppStore.js'

export default function RagEngineSelector(){
  const { ragProvider, setRagProvider } = useAppStore()
  const [providers, setProviders] = useState({})
  const [loading, setLoading] = useState(true)

  useEffect(()=>{
    (async()=>{
      try {
        const res = await api.ragProviders()
        setProviders(res)
      } finally {
        setLoading(false)
      }
    })()
  },[])

  const entries = Object.entries(providers)

  return (
    <div className="flex items-center gap-2">
      <span className="text-sm text-muted">RAG:</span>
      <select
        className="px-2 py-1 rounded-lg bg-soft outline-none"
        value={ragProvider || ''}
        onChange={(e)=>setRagProvider(e.target.value || null)}
      >
        <option value="">(mock)</option>
        {entries.map(([name, info])=>(
          <option key={name} value={name}>
            {name}{info.online ? '' : ' (offline)'}
          </option>
        ))}
      </select>
      {loading && <span className="text-xs text-muted">…</span>}
    </div>
  )
}
