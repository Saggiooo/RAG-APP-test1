import axios from 'axios'

// Risoluzione URL backend:
// 1. Electron -> chiede al main process (porta gestita da python-runner)
// 2. Browser/Docker -> VITE_BACKEND_URL oppure default http://<host>:8765
let cachedBase = null
async function baseURL() {
  if (cachedBase) return cachedBase
  if (window.electronAPI?.getBackendBaseUrl) {
    cachedBase = await window.electronAPI.getBackendBaseUrl()
  } else {
    cachedBase = import.meta.env.VITE_BACKEND_URL || `http://${window.location.hostname}:8765`
  }
  return cachedBase
}

export const api = {
  async listProjects(){
    const res = await axios.get(`${await baseURL()}/projects`)
    return res.data
  },
  async createProject(payload){
    const res = await axios.post(`${await baseURL()}/projects`, payload)
    return res.data
  },
  async listFiles(projectId){
    const res = await axios.get(`${await baseURL()}/projects/${projectId}/files`)
    return res.data.files
  },
  async getTree(projectId){
    const res = await axios.get(`${await baseURL()}/projects/${projectId}/tree`)
    return res.data
  },
  async deletePath(path, recursive=false){
    const res = await axios.delete(`${await baseURL()}/file`, { params: { path, recursive } })
    return res.data
  },
  async getFile(path){
    const res = await axios.get(`${await baseURL()}/file`, { params: { path } })
    return res.data.content
  },
  async getFileB64(path){
    const res = await axios.get(`${await baseURL()}/file/b64`, { params: { path } })
    return res.data // {mime, data}
  },

  // Modelli disponibili su Ollama (via backend)
  async listModels(){
    const res = await axios.get(`${await baseURL()}/models`)
    return res.data // modelli generativi validati + dettagli/esclusioni diagnostiche
  },

  // Cartelle disponibili sotto DOCUMENTS_ROOT (browser/Docker mode)
  async browseDocuments(){
    const res = await axios.get(`${await baseURL()}/browse/documents`)
    return res.data // {available, root, folders: [...]}
  },

  // Upload di una cartella scelta dal Finder (browser/Docker mode)
  async uploadFolder(folderName, files){
    const fd = new FormData()
    fd.append('folder_name', folderName)
    for (const f of files) fd.append('files', f, f.name)
    const res = await axios.post(`${await baseURL()}/upload/folder`, fd)
    return res.data // {ok, folder_path, saved}
  },

  // Credenziali salvate dal backend in DATA_DIR/settings.json
  async getOpenAIKey(){
    const res = await axios.get(`${await baseURL()}/settings/openai-key`)
    return res.data // {configured, key}
  },
  async saveOpenAIKey(key){
    const res = await axios.put(`${await baseURL()}/settings/openai-key`, { key: key || '' })
    return res.data // {configured}
  },

  // RAG multi-pipeline bridge
  async ragProviders(){ return (await axios.get(`${await baseURL()}/rag/providers`)).data },
  async ragPipelines(projectId = null){
    const params = projectId == null ? {} : { project_id: projectId }
    return (await axios.get(`${await baseURL()}/rag/pipelines`, { params })).data
  },
  async ragIndex(pipeline_id, project_id, folder_path, prepare_all = false){
    return (await axios.post(`${await baseURL()}/rag/index`, { pipeline_id, project_id, folder_path, prepare_all })).data
  },
  async ragEnsureIndex(pipeline_id, project_id, prepare_all = true){
    return (await axios.post(`${await baseURL()}/rag/ensure_index`, { pipeline_id, project_id, prepare_all })).data
  },
  async ragArtifacts(project_id){
    return (await axios.get(`${await baseURL()}/rag/projects/${project_id}/artifacts`)).data
  },
  async ragDocuments(project_id){
    return (await axios.get(`${await baseURL()}/rag/projects/${project_id}/documents`)).data
  },
  async ragDocumentStructure(project_id, document_id){
    return (await axios.get(`${await baseURL()}/rag/projects/${project_id}/documents/${document_id}/structure`)).data
  },
  async ragVisualElementUrl(project_id, visual_id){
    return `${await baseURL()}/rag/projects/${project_id}/visual-elements/${visual_id}/image`
  },
  async ragQuery(pipeline_id, project_id, question, top_k = 4, model, history = [], openai_api_key = '') {
    return (
      await axios.post(`${await baseURL()}/rag/query`, {
        pipeline_id, project_id, question, top_k, model, history, openai_api_key: openai_api_key || null
      })
    ).data
  },

  /**
   * Query RAG in streaming (NDJSON).
   * callbacks: { onMeta(meta), onDelta(text), onReset(event), onDone(benchmark), onError(err) }
   * "reset": la cascata ha scartato una risposta di rifiuto e rigenera dal livello successivo.
   */
  async ragQueryStream(pipeline_id, project_id, question, model, history = [], openai_api_key = '', callbacks = {}) {
    const { onMeta, onDelta, onReset, onDone, onError } = callbacks
    try {
      const res = await fetch(`${await baseURL()}/rag/query/stream`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pipeline_id, project_id, question, model, history, openai_api_key: openai_api_key || null }),
      })
      if (!res.ok || !res.body) throw new Error(`HTTP ${res.status}`)

      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() // ultima riga forse incompleta: la teniamo nel buffer
        for (const line of lines) {
          if (!line.trim()) continue
          let ev
          try { ev = JSON.parse(line) } catch { continue }
          if (ev.type === 'meta') onMeta?.(ev)
          else if (ev.type === 'delta') onDelta?.(ev.text)
          else if (ev.type === 'reset') onReset?.(ev)
          else if (ev.type === 'done') onDone?.(ev.benchmark)
          else if (ev.type === 'error') throw new Error(ev.message || ev.code || 'Errore pipeline RAG')
        }
      }
      const tail = `${buffer}${decoder.decode()}`.trim()
      if (tail) {
        const ev = JSON.parse(tail)
        if (ev.type === 'meta') onMeta?.(ev)
        else if (ev.type === 'delta') onDelta?.(ev.text)
        else if (ev.type === 'reset') onReset?.(ev)
        else if (ev.type === 'done') onDone?.(ev.benchmark)
        else if (ev.type === 'error') throw new Error(ev.message || ev.code || 'Errore pipeline RAG')
      }
    } catch (err) {
      onError?.(err)
    }
  },

  // Chats
  async listChats(project_id){ return (await axios.get(`${await baseURL()}/projects/${project_id}/chats`)).data },
  async getChat(chat_id){ return (await axios.get(`${await baseURL()}/chats/${chat_id}`)).data },
  async createChat(project_id, title, model, pipeline_id, messages){
    return (await axios.post(`${await baseURL()}/chats`, { project_id, title, model, pipeline_id, messages })).data
  },
  async updateChat(chat_id, payload){
    return (await axios.put(`${await baseURL()}/chats/${chat_id}`, payload)).data
  },
  async deleteChat(chat_id){ return (await axios.delete(`${await baseURL()}/chats/${chat_id}`)).data },
}
