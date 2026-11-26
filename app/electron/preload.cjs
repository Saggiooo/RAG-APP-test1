// app/electron/preload.cjs
const { contextBridge, ipcRenderer } = require('electron')

console.log('[preload] loaded')

contextBridge.exposeInMainWorld('electronAPI', {
  chooseFolder: () => ipcRenderer.invoke('dialog:chooseFolder'),
  openPath: (p) => ipcRenderer.invoke('os:openPath', p),
  getBackendBaseUrl: () => ipcRenderer.invoke('backend:getBaseUrl'),
  getOpenAIKey: () => ipcRenderer.invoke('credentials:getOpenAIKey'),
  setOpenAIKey: (value) => ipcRenderer.invoke('credentials:setOpenAIKey', value)
})
