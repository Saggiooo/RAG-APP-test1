import React, { useEffect, useState } from 'react'
import { useAppStore } from '../../store/useAppStore.js'
import UIIcon from '../UIIcon.jsx'

export default function SettingsPanel() {
  const { openAIKey, setOpenAIKey, closeSettings } = useAppStore()
  const [draft, setDraft] = useState(openAIKey)
  const [visible, setVisible] = useState(false)
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)

  useEffect(() => setDraft(openAIKey), [openAIKey])

  const save = async () => {
    setSaving(true)
    setSaved(false)
    try {
      await setOpenAIKey(draft)
      setSaved(true)
      window.setTimeout(() => setSaved(false), 2200)
    } finally {
      setSaving(false)
    }
  }

  const remove = async () => {
    setDraft('')
    await setOpenAIKey('')
    setSaved(false)
  }

  return (
    <div className="settings-panel">
      <div className="settings-header">
        <div>
          <p className="settings-eyebrow">Configurazione</p>
          <h2 className="settings-title">Impostazioni</h2>
        </div>
        <button onClick={closeSettings} className="quiet-icon-btn" title="Chiudi impostazioni" aria-label="Chiudi impostazioni">
          <UIIcon name="close" size={14} />
        </button>
      </div>

      <div className="settings-content custom-scrollbar">
        <section className="credential-card">
          <div className="credential-icon"><UIIcon name="key" size={17} /></div>
          <div>
            <h3>OpenAI API</h3>
            <p>Abilita i modelli OpenAI e la vision cloud della pipeline multimodale.</p>
          </div>
          <span className={`credential-status ${openAIKey ? 'is-connected' : ''}`}>
            <span className="status-dot" />{openAIKey ? 'Configurata' : 'Non configurata'}
          </span>
        </section>

        <div className="settings-field">
          <label className="field-label" htmlFor="openai-key">API key</label>
          <div className="secret-input-wrap">
            <input
              id="openai-key"
              className="input secret-input"
              type={visible ? 'text' : 'password'}
              value={draft}
              onChange={(event) => { setDraft(event.target.value); setSaved(false) }}
              onKeyDown={(event) => event.key === 'Enter' && save()}
              placeholder="sk-…"
              spellCheck="false"
              autoComplete="off"
            />
            <button className="secret-toggle" onClick={() => setVisible((value) => !value)} title={visible ? 'Nascondi chiave' : 'Mostra chiave'} aria-label={visible ? 'Nascondi chiave' : 'Mostra chiave'}>
              <UIIcon name={visible ? 'eyeOff' : 'eye'} size={14} />
            </button>
          </div>
          <div className="security-note">
            <UIIcon name="shield" size={13} />
            <span>In Electron la chiave viene cifrata tramite il sistema operativo. Nel browser resta salvata in chiaro sulla macchina che esegue il backend (settings.json) e vale anche dopo il riavvio. Con Selective Multimodal, al massimo le immagini selezionate dal retrieval locale vengono inviate a OpenAI.</span>
          </div>
        </div>

        <div className="settings-actions">
          {openAIKey && <button className="secondary-btn" onClick={remove}>Rimuovi</button>}
          <button className="primary-btn" onClick={save} disabled={saving || !draft.trim() || draft.trim() === openAIKey}>
            <UIIcon name={saved ? 'check' : 'save'} size={13} />
            {saving ? 'Salvataggio…' : saved ? 'Salvata' : 'Salva chiave'}
          </button>
        </div>
      </div>
    </div>
  )
}
