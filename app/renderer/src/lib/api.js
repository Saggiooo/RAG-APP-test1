import axios from 'axios'

async function baseURL(){
  const u = await window.electronAPI.getBackendBaseUrl()
  return u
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
  async sendChat(body){
    const res = await axios.post(`${await baseURL()}/chat`, body)
    return res.data
  },
  // RAG bridge
  async ragProviders(){ return (await axios.get(`${await baseURL()}/rag/providers`)).data },
  async ragIndex(provider, project_id, folder_path){
    return (await axios.post(`${await baseURL()}/rag/index`, { provider, project_id, folder_path })).data
  },
  async ragEnsureIndex(provider, project_id){
    return (await axios.post(`${await baseURL()}/rag/ensure_index`, { provider, project_id })).data
  },
  async ragQuery(provider, project_id, question, top_k = 4, model, history = []) {
    return (
      await axios.post(`${await baseURL()}/rag/query`, {
        provider,
        project_id,
        question,
        top_k,    // ✅ Mantenuto
        model,    // ✅ Mantenuto
        history   // 👈 NUOVO: Passiamo lo storico al backend
      })
    ).data
  },

    // Chats
  async listChats(project_id){ return (await axios.get(`${await baseURL()}/projects/${project_id}/chats`)).data },
  async getChat(chat_id){ return (await axios.get(`${await baseURL()}/chats/${chat_id}`)).data },
  async createChat(project_id, title, model, provider, messages){
    return (await axios.post(`${await baseURL()}/chats`, { project_id, title, model, provider, messages })).data
  },
  async updateChat(chat_id, payload){
    return (await axios.put(`${await baseURL()}/chats/${chat_id}`, payload)).data
  },
  async deleteChat(chat_id){ return (await axios.delete(`${await baseURL()}/chats/${chat_id}`)).data },

}
