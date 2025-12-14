import React from 'react'
import { useAppStore } from '../../store/useAppStore'

// Definizione dei temi disponibili (ID deve coincidere con le classi CSS in index.css)
const THEMES = [
  { id: 'theme-blue-ocean', name: 'Blue Ocean', color: '#0b1121', accent: '#3b82f6' },
  { id: 'theme-midnight',   name: 'Midnight Pro', color: '#000000', accent: '#ffffff' },
  { id: 'theme-forest',     name: 'Forest Deep',  color: '#011410', accent: '#059669' },
  { id: 'theme-cyber',      name: 'Cyber Punk',   color: '#0f0a1e', accent: '#d946ef' },
  { id: 'theme-coffee',     name: 'Coffee Grind', color: '#1c1917', accent: '#ea580c' },
]

export default function SettingsPanel() {
  const { theme, setTheme, closeSettings } = useAppStore()

  return (
    <div className="flex flex-col h-full bg-panel text-text animate-in slide-in-from-left duration-300">
      
      {/* HEADER */}
      <div className="flex-none p-4 flex items-center justify-between border-b border-white/10">
        <h2 className="text-xl font-bold flex items-center gap-2">
          <span>⚙️</span> Impostazioni
        </h2>
        <button onClick={closeSettings} className="btn-2 text-muted hover:text-text">
          ✕
        </button>
      </div>

      {/* CONTENUTO SCROLLABILE */}
      <div className="flex-1 overflow-y-auto p-4 custom-scrollbar">
        
        {/* SEZIONE TEMI */}
        <div className="mb-6">
          <h3 className="text-sm font-bold text-muted uppercase tracking-wider mb-3">Aspetto</h3>
          
          <div className="grid grid-cols-1 gap-3">
            {THEMES.map((t) => (
              <button
                key={t.id}
                onClick={() => setTheme(t.id)}
                className={`flex items-center gap-4 p-3 rounded-xl border transition-all text-left group ${
                  theme === t.id 
                    ? 'bg-soft border-blue-500 shadow-md ring-1 ring-blue-500/50' 
                    : 'bg-transparent border-white/5 hover:bg-white/5'
                }`}
              >
                {/* Anteprima Colore (Cerchio bicolore) */}
                <div className="w-10 h-10 rounded-full shadow-inner border border-white/10 flex overflow-hidden shrink-0">
                    <div className="w-1/2 h-full" style={{ backgroundColor: t.color }}></div>
                    <div className="w-1/2 h-full" style={{ backgroundColor: t.accent }}></div>
                </div>

                <div className="flex-1">
                  <div className={`font-medium ${theme === t.id ? 'text-white' : 'text-gray-300 group-hover:text-white'}`}>
                    {t.name}
                  </div>
                  <div className="text-xs text-muted">
                    {theme === t.id ? 'Attivo' : 'Clicca per attivare'}
                  </div>
                </div>

                {/* Spunta se attivo */}
                {theme === t.id && (
                  <div className="w-6 h-6 rounded-full bg-blue-500 flex items-center justify-center text-white text-xs">
                    ✓
                  </div>
                )}
              </button>
            ))}
          </div>
        </div>

        {/* ALTRE SEZIONI FUTURE (es. Chiavi API, Lingua) */}
        <div className="mb-6 opacity-50">
          <h3 className="text-sm font-bold text-muted uppercase tracking-wider mb-3">Generale (Prossimamente)</h3>
          <div className="p-4 rounded-xl border border-white/5 bg-white/5 text-sm text-muted">
            Altre impostazioni arriveranno qui...
          </div>
        </div>

      </div>
    </div>
  )
}