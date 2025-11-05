import { app, BrowserWindow, ipcMain, dialog, shell } from 'electron'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { spawnPython, killPython, getBackendUrl } from './python-runner.js'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)

let win = null

function createWindow () {
  console.log('[main] creating window...')
  win = new BrowserWindow({
    width: 1360,
    height: 900,
    backgroundColor: '#111111',
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'), // CJS preload
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false
    }
  })

  const devUrl = process.env.VITE_DEV_SERVER_URL
  if (devUrl) {
    console.log('[main] loading dev URL:', devUrl)
    win.loadURL(devUrl)
  } else {
    const htmlPath = path.join(__dirname, '../renderer/index.html')
    console.log('[main] loading file:', htmlPath)
    win.loadFile(htmlPath)
  }

  win.on('closed', () => { win = null })
}

// ===== App lifecycle =====
app.whenReady().then(async () => {
  try {
    console.log('[main] app ready, spawning python...')
    await spawnPython()               // commenta questa riga se vuoi testare la UI senza backend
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

// Optional: extra error logs
process.on('uncaughtException', (err) => console.error('[main] uncaughtException:', err))
process.on('unhandledRejection', (reason) => console.error('[main] unhandledRejection:', reason))
