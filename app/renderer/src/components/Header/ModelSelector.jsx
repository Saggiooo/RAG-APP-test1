import React, { useState } from 'react'
import { useAppStore } from '../../store/useAppStore.js'

export default function ModelSelector(){
  const { model, setModel } = useAppStore()
  const [online, setOnline] = useState(false)
  return (
    <div className="inline-flex items-center gap-2">
      <select value={model} onChange={(e)=>setModel(e.target.value)} className="btn bg-soft/80">
        <option>qwen2.5 7b</option>
        <option>gpt-4o-mini</option>
        <option>llama3.1 8b</option>
      </select>
      <span className={`text-sm ${online?'text-green-400':'text-orange-400'}`}>{online?'online':'offline'}</span>
    </div>
  )
}