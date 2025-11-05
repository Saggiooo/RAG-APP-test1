import React from 'react'

const dummy = [
  'Risoluzione Pratiche plotter',
  'Massimizzazione profitti',
  'Riassunto PDF lorem ipsum',
  'Gestione dei rischi',
  'Analisi SWAT del plotter',
  'Harry Plotter 2025'
]

export default function ChatsSection(){
  return (
    <ul className="space-y-2">
      {dummy.map((c)=>(
        <li key={c} className="hover:underline cursor-pointer">{c}</li>
      ))}
    </ul>
  )
}
