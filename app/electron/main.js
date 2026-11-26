import { app, BrowserWindow, ipcMain, dialog, shell, safeStorage } from 'electron'
import path from 'node:path'
import fs from 'node:fs'
import { fileURLToPath } from 'node:url'
import { spawnPython, killPython, getBackendUrl } from './python-runner.js'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)

let win = null

// Imposta il nome dell'app PRIMA che Electron sia ready (macOS menu/app support dir)
app.name = 'RAG Studio'

function createWindow () {
 


  win = new BrowserWindow({
    title: 'RAG Studio',
    width: 1360,
    height: 900,
    backgroundColor: '#111111',
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false
    }
  })

  const devUrl = process.env.VITE_DEV_SERVER_URL
  if (devUrl) win.loadURL(devUrl)
  else win.loadFile(path.join(__dirname, '../renderer/index.html'))

  // Forza comunque il titolo dopo il load (in caso l'HTML lo sovrascriva)
  win.on('page-title-updated', (e) => {
    e.preventDefault()
    win.setTitle('RAG Studio')
  })
}

// ===== App lifecycle =====
app.whenReady().then(async () => {
  try {
    await spawnPython()
  } catch (e) {
    console.error('[main] backend failed to start, continuing UI:', e)
  } finally {
    createWindow()
  }
})

app.on('window-all-closed', () => {
  killPython()
  if (process.platform !== 'darwin') app.quit()
})

app.on('activate', () => {
  if (BrowserWindow.getAllWindows().length === 0) createWindow()
})

// ===== IPC handlers =====
ipcMain.handle('dialog:chooseFolder', async () => {
  const res = await dialog.showOpenDialog({ properties: ['openDirectory'] })
  return res.canceled ? null : res.filePaths[0]
})

ipcMain.handle('os:openPath', async (_e, p) => shell.openPath(p))
ipcMain.handle('backend:getBaseUrl', async () => getBackendUrl())

function openAICredentialPath() {
  return path.join(app.getPath('userData'), 'openai-api-key.bin')
}

ipcMain.handle('credentials:getOpenAIKey', async () => {
  const credentialPath = openAICredentialPath()
  if (!safeStorage.isEncryptionAvailable() || !fs.existsSync(credentialPath)) return ''
  try {
    return safeStorage.decryptString(fs.readFileSync(credentialPath))
  } catch (error) {
    console.error('[credentials] OpenAI key read failed:', error)
    return ''
  }
})

ipcMain.handle('credentials:setOpenAIKey', async (_event, value) => {
  const credentialPath = openAICredentialPath()
  const key = String(value || '').trim()
  if (!key) {
    if (fs.existsSync(credentialPath)) fs.unlinkSync(credentialPath)
    return { configured: false }
  }
  if (!safeStorage.isEncryptionAvailable()) throw new Error('Cifratura credenziali non disponibile')
  fs.mkdirSync(path.dirname(credentialPath), { recursive: true })
  fs.writeFileSync(credentialPath, safeStorage.encryptString(key), { mode: 0o600 })
  return { configured: true }
})
