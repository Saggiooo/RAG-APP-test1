import React, { useState } from 'react'
import { useAppStore } from '../../store/useAppStore.js'
import { api } from '../../lib/api.js'

export default function ChatView(){
  const { selectedProject, model, messages, pushMessage } = useAppStore()
  const [input, setInput] = useState('')

  const send = async ()=>{
    if(!input.trim()) return
    pushMessage({ role:'user', content: input })
    setInput('')
    const res = await api.sendChat({ project_id: selectedProject?.id, model, prompt: input })
    pushMessage({ role:'assistant', content: res.answer, citations: res.citations || [] })
  }

  return (
    <div className="h-full flex flex-col">
      <div className="flex-1 overflow-auto space-y-4 pr-2">
        {messages.map((m,i)=> (
          <div key={i} className={`max-w-[70%] ${m.role==='user'?'ml-auto text-right':''}`}>
            <div className="bg-soft rounded-2xl px-4 py-2 inline-block">{m.content}</div>
            {m.citations?.length ? (
              <div className="mt-2 flex gap-2 flex-wrap">
                {m.citations.map((c,j)=>(
                  <span key={j} className="badge">{c}</span>
                ))}
              </div>
            ):null}
          </div>
        ))}
      </div>
      <div className="mt-4 flex items-center gap-2">
        <input value={input} onChange={(e)=>setInput(e.target.value)}
               placeholder="Fai una domanda" className="flex-1 px-4 py-3 rounded-full bg-soft outline-none" />
        <button className="btn" onClick={send}>Invia</button>
      </div>
    </div>
  )
}